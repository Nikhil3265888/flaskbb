"""Collect the "after" metrics and compare them with the baseline.

Run from the repository root (takes a few minutes, because it runs the
whole FlaskBB test suite once under coverage):

    uv run --no-sync python plugins/flaskbb-plugin-guard/scripts/after_metrics.py

Raw tool output is saved to project-docs/after/ and a before/after table is
written to project-docs/after/comparison.md.
"""

import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PLUGIN = "plugins/flaskbb-plugin-guard"
PLUGIN_PKG = f"{PLUGIN}/flaskbb_guard"
OUT_DIR = REPO_ROOT / "project-docs" / "after"
# Generated database migrations are left out of the static metrics, as in the baseline.
EXCLUDE = "*migrations*"

# Baseline values measured on the unmodified fork (project-docs/baseline/).
BASELINE = {
    "flaskbb_tests": 812,
    "flaskbb_warnings": 90,
    "flaskbb_coverage": 78,
    "cc_average": 2.45,
    "cc_rank": "A",
    "cc_blocks": 1388,
    "loc": 23685,
    "sloc": 14758,
    "comment_pct": 19,
}


def run(name, cmd, env=None):
    """Run a command, save its output to OUT_DIR/<name>.txt and return it."""
    print(f"  running: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, **(env or {})},
    )
    output = result.stdout + result.stderr
    (OUT_DIR / f"{name}.txt").write_text(output, encoding="utf-8", newline="\n")
    return output


def pytest_summary(output):
    """Read '812 passed, 5 skipped, 90 warnings in 60.1s' style lines."""
    counts = {}
    for number, word in re.findall(r"(\d+) (passed|failed|skipped|warnings?|errors?)", output):
        counts[word.rstrip("s")] = int(number)
    seconds = re.search(r" in ([\d.]+)s", output)
    counts["seconds"] = float(seconds.group(1)) if seconds else None
    return counts


def coverage_total(output):
    match = re.search(r"^TOTAL\s.*?(\d+)%\s*$", output, re.MULTILINE)
    return int(match.group(1)) if match else None


def radon_cc(output):
    blocks = re.search(r"(\d+) blocks", output)
    average = re.search(r"Average complexity: ([A-F]) \(([\d.]+)\)", output)
    return {
        "blocks": int(blocks.group(1)) if blocks else None,
        "rank": average.group(1) if average else None,
        "average": round(float(average.group(2)), 2) if average else None,
    }


def radon_raw(output):
    total = output.split("** Total **")[-1]

    def number(label):
        match = re.search(rf"^\s*{re.escape(label)}:\s*(\d+)", total, re.MULTILINE)
        return int(match.group(1)) if match else None

    comment = re.search(r"\(C \+ M % L\):\s*(\d+)%", total)
    return {
        "loc": number("LOC"),
        "sloc": number("SLOC"),
        "comment_pct": int(comment.group(1)) if comment else None,
    }


def radon_mi_ranks(output):
    ranks = re.findall(r" - ([A-C]) \(", output)
    return {rank: ranks.count(rank) for rank in "ABC"}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Collecting after-metrics (this takes a few minutes)...")

    # 1. FlaskBB regression suite under coverage (same method as the baseline)
    core_env = {"COVERAGE_FILE": str(OUT_DIR / ".coverage.core")}
    core_tests = pytest_summary(
        run(
            "flaskbb_tests",
            [sys.executable, "-m", "coverage", "run", "-m", "pytest", "-n0"],
            env=core_env,
        )
    )
    core_cov = coverage_total(
        run("flaskbb_coverage", [sys.executable, "-m", "coverage", "report"], env=core_env)
    )

    # 2. Plugin tests and plugin coverage
    plugin_env = {"COVERAGE_FILE": str(OUT_DIR / ".coverage.plugin")}
    plugin_tests = pytest_summary(
        run(
            "plugin_tests",
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                "--source=flaskbb_guard",
                "-m",
                "pytest",
                f"{PLUGIN}/tests",
                "-n0",
            ],
            env=plugin_env,
        )
    )
    plugin_cov = coverage_total(
        run(
            "plugin_coverage",
            [
                sys.executable,
                "-m",
                "coverage",
                "report",
                "--include=*/flaskbb_guard/*",
                "--omit=*/migrations/*",
                "--show-missing",
            ],
            env=plugin_env,
        )
    )

    # 3. Static metrics: core (should be unchanged) and the new plugin
    core_cc = radon_cc(
        run("radon_cc_flaskbb", ["uvx", "radon", "cc", "flaskbb", "-a", "-s", "-e", EXCLUDE])
    )
    core_raw = radon_raw(
        run("radon_raw_flaskbb", ["uvx", "radon", "raw", "flaskbb", "-s", "-e", EXCLUDE])
    )
    plugin_cc = radon_cc(
        run("radon_cc_plugin", ["uvx", "radon", "cc", PLUGIN_PKG, "-a", "-s", "-e", EXCLUDE])
    )
    plugin_raw = radon_raw(
        run("radon_raw_plugin", ["uvx", "radon", "raw", PLUGIN_PKG, "-s", "-e", EXCLUDE])
    )
    plugin_mi = radon_mi_ranks(
        run("radon_mi_plugin", ["uvx", "radon", "mi", PLUGIN_PKG, "-s", "-e", EXCLUDE])
    )

    # 4. Lint and security on the plugin
    ruff_out = run("ruff_plugin", ["uvx", "ruff", "check", PLUGIN])
    bandit_out = run("bandit_plugin", ["uvx", "bandit", "-r", PLUGIN_PKG, "-ll"])
    ruff_ok = "All checks passed" in ruff_out
    bandit_ok = "No issues identified" in bandit_out

    for name in (".coverage.core", ".coverage.plugin"):
        (OUT_DIR / name).unlink(missing_ok=True)

    b = BASELINE
    rows = [
        ("FlaskBB tests passed", b["flaskbb_tests"], core_tests.get("passed")),
        ("FlaskBB tests failed", 0, core_tests.get("failed", 0)),
        ("FlaskBB test warnings", b["flaskbb_warnings"], core_tests.get("warning", 0)),
        ("FlaskBB coverage (%)", b["flaskbb_coverage"], core_cov),
        (
            "FlaskBB average complexity",
            f"{b['cc_rank']} ({b['cc_average']})",
            f"{core_cc['rank']} ({core_cc['average']})",
        ),
        ("FlaskBB blocks analysed", b["cc_blocks"], core_cc["blocks"]),
        ("FlaskBB LOC", b["loc"], core_raw["loc"]),
        ("FlaskBB SLOC", b["sloc"], core_raw["sloc"]),
        ("FlaskBB comment ratio (%)", b["comment_pct"], core_raw["comment_pct"]),
    ]
    plugin_rows = [
        ("Plugin tests passed", plugin_tests.get("passed")),
        ("Plugin tests skipped (real-model tests)", plugin_tests.get("skipped", 0)),
        ("Plugin tests failed", plugin_tests.get("failed", 0)),
        ("Plugin test time (s)", plugin_tests.get("seconds")),
        ("Plugin coverage (%)", plugin_cov),
        (
            "Plugin average complexity",
            f"{plugin_cc['rank']} ({plugin_cc['average']}) over {plugin_cc['blocks']} blocks",
        ),
        ("Plugin LOC", plugin_raw["loc"]),
        ("Plugin SLOC", plugin_raw["sloc"]),
        ("Plugin comment ratio (%)", plugin_raw["comment_pct"]),
        (
            "Plugin maintainability index (files per rank)",
            ", ".join(f"{k}: {v}" for k, v in plugin_mi.items()),
        ),
        ("Ruff lint", "passed" if ruff_ok else "issues found (see ruff_plugin.txt)"),
        ("Bandit security scan", "no issues" if bandit_ok else "see bandit_plugin.txt"),
    ]

    lines = [
        "# After-metrics: before/after comparison",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## FlaskBB core (regression check)",
        "",
        "Static metrics (complexity, LOC) exclude generated migration files.",
        "",
        "| Metric | Baseline | After |",
        "|---|---|---|",
        *[f"| {name} | {before} | {after} |" for name, before, after in rows],
        "",
        "## FlaskBB-Guard plugin (new code)",
        "",
        "| Metric | Value |",
        "|---|---|",
        *[f"| {name} | {value} |" for name, value in plugin_rows],
        "",
        "Raw tool output for every number is in the .txt files in this folder.",
        "",
    ]
    (OUT_DIR / "comparison.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")

    print()
    print(f"{'Metric':<45} {'Baseline':>12} {'After':>12}")
    for name, before, after in rows:
        print(f"{name:<45} {before!s:>12} {after!s:>12}")
    print()
    for name, value in plugin_rows:
        print(f"{name:<45} {value!s:>25}")
    print(f"\nResults written to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
