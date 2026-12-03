"""Evaluate the FlaskBB-Guard classifiers on a labelled dataset.

Compares the keyword baseline with the toxic-bert AI model and writes the
results to project-docs/evaluation/ in the repository.

Usage (from the repository root):
    uv run --no-sync python plugins/flaskbb-plugin-guard/evaluation/evaluate.py
    uv run --no-sync python plugins/flaskbb-plugin-guard/evaluation/evaluate.py --no-ai

The classifier module is loaded straight from its file, so FlaskBB does not
need to be running and no database is used.
"""

import argparse
import csv
import importlib.util
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN_DIR = HERE.parent
REPO_ROOT = PLUGIN_DIR.parent.parent
DATASET = HERE / "dataset.csv"
OUT_DIR = REPO_ROOT / "project-docs" / "evaluation"
THRESHOLDS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
DEFAULT_THRESHOLD = 0.5  # the plugin's default setting (50), chosen from this evaluation


def load_classifier_module():
    path = PLUGIN_DIR / "flaskbb_guard" / "classifier.py"
    spec = importlib.util.spec_from_file_location("guard_classifier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_dataset():
    with open(DATASET, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["label"] = int(row["label"])
    return rows


def metrics(y_true, y_pred):
    tp = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred, strict=True) if t == 1 and p == 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    accuracy = (tp + tn) / len(y_true)
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "accuracy": round(accuracy, 3),
    }


def score_all(classifier, rows):
    classifier.score("warm up")  # load the model before timing
    scores, latencies = [], []
    for row in rows:
        result = classifier.score(row["text"])
        scores.append(result.score)
        latencies.append(result.latency_ms)
    return scores, latencies


def evaluate(name, scores, latencies, rows):
    y_true = [r["label"] for r in rows]
    sweep = []
    for t in THRESHOLDS:
        m = metrics(y_true, [1 if s >= t else 0 for s in scores])
        sweep.append({"threshold": t, **m})
    best = max(sweep, key=lambda m: (m["f1"], m["threshold"]))
    default = next(m for m in sweep if m["threshold"] == DEFAULT_THRESHOLD)
    ordered = sorted(latencies)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    return {
        "classifier": name,
        "default": default,
        "best": best,
        "sweep": sweep,
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 2),
            "median": round(statistics.median(latencies), 2),
            "p95": round(p95, 2),
        },
    }


def hard_case_recall(rows, scores, threshold):
    """Accuracy on the 'hard' rows only (sarcasm, no keyword, etc.)."""
    hard = [(r, s) for r, s in zip(rows, scores, strict=True) if r["note"].startswith("hard")]
    if not hard:
        return None
    correct = sum(1 for r, s in hard if (1 if s >= threshold else 0) == r["label"])
    return {"rows": len(hard), "correct": correct, "accuracy": round(correct / len(hard), 3)}


def write_outputs(results, rows, all_scores):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8", newline="\n"
    )

    # every row with each classifier's score, so mistakes can be discussed
    with open(OUT_DIR / "predictions.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        names = list(all_scores)
        writer.writerow(["id", "text", "label", "note", *[f"{n}_score" for n in names]])
        for i, row in enumerate(rows):
            writer.writerow(
                [row["id"], row["text"], row["label"], row["note"]]
                + [round(all_scores[n][i], 4) for n in names]
            )

    lines = [
        "# FlaskBB-Guard evaluation results",
        "",
        f"Generated: {results['generated']}",
        "",
        f"Dataset: {results['dataset_size']} posts "
        f"({results['toxic']} toxic, {results['non_toxic']} non-toxic, "
        f"{results['hard_cases']} hard cases)",
        "",
        f"Default threshold: {DEFAULT_THRESHOLD}",
        "",
        "## Summary at the default threshold",
        "",
        "| Classifier | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN "
        "| Hard-case accuracy | Mean latency (ms) | p95 latency (ms) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results["classifiers"]:
        d, lat, h = r["default"], r["latency_ms"], r["hard_cases"]
        lines.append(
            f"| {r['classifier']} | {d['precision']} | {d['recall']} | {d['f1']} "
            f"| {d['accuracy']} | {d['tp']} | {d['fp']} | {d['fn']} | {d['tn']} "
            f"| {h['correct']}/{h['rows']} ({h['accuracy']}) "
            f"| {lat['mean']} | {lat['p95']} |"
        )

    for r in results["classifiers"]:
        d = r["default"]
        lines += [
            "",
            f"## {r['classifier']}: confusion matrix (threshold {DEFAULT_THRESHOLD})",
            "",
            "| | Predicted toxic | Predicted safe |",
            "|---|---|---|",
            f"| **Actually toxic** | {d['tp']} (TP) | {d['fn']} (FN) |",
            f"| **Actually safe** | {d['fp']} (FP) | {d['tn']} (TN) |",
            "",
            f"### {r['classifier']}: threshold sweep",
            "",
            "| Threshold | Precision | Recall | F1 | Accuracy |",
            "|---|---|---|---|---|",
        ]
        for m in r["sweep"]:
            lines.append(
                f"| {m['threshold']} | {m['precision']} | {m['recall']} "
                f"| {m['f1']} | {m['accuracy']} |"
            )
        b = r["best"]
        lines.append("")
        lines.append(f"Best F1: **{b['f1']}** at threshold **{b['threshold']}**.")

    lines += ["", "## Misclassified posts at the default threshold", ""]
    for name, scores in all_scores.items():
        lines += [
            f"### {name}",
            "",
            "| id | text | true label | score | note |",
            "|---|---|---|---|---|",
        ]
        for row, s in zip(rows, scores, strict=True):
            if (1 if s >= DEFAULT_THRESHOLD else 0) != row["label"]:
                kind = "toxic" if row["label"] else "safe"
                lines.append(f"| {row['id']} | {row['text']} | {kind} | {s:.3f} | {row['note']} |")
        lines.append("")

    (OUT_DIR / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    try:  # the chart is optional: it needs matplotlib
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(7, 4.5))
        for r in results["classifiers"]:
            ax.plot(
                [m["threshold"] for m in r["sweep"]],
                [m["f1"] for m in r["sweep"]],
                marker="o",
                label=f"{r['classifier']} F1",
            )
        ax.axvline(DEFAULT_THRESHOLD, linestyle="--", color="grey", label="default threshold")
        ax.set_xlabel("Threshold")
        ax.set_ylabel("F1 score")
        ax.set_ylim(0, 1.05)
        ax.set_title("F1 score by threshold: keyword vs toxic-bert")
        ax.legend()
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(OUT_DIR / "f1_by_threshold.png", dpi=150)
        print(f"Chart saved: {OUT_DIR / 'f1_by_threshold.png'}")
    except ImportError:
        print("matplotlib not installed, so the chart was skipped (tables are still written).")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-ai", action="store_true", help="only evaluate the keyword baseline")
    args = parser.parse_args()

    module = load_classifier_module()
    rows = load_dataset()

    classifiers = [module.KeywordClassifier()]
    if not args.no_ai:
        if module.ai_available():
            classifiers.append(module.TransformerClassifier())
        else:
            print("transformers/torch not installed: evaluating the keyword baseline only.")

    results = {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "dataset_size": len(rows),
        "toxic": sum(r["label"] for r in rows),
        "non_toxic": sum(1 for r in rows if r["label"] == 0),
        "hard_cases": sum(1 for r in rows if r["note"].startswith("hard")),
        "classifiers": [],
    }
    all_scores = {}
    for clf in classifiers:
        print(f"Scoring {len(rows)} posts with the {clf.name} classifier...")
        scores, latencies = score_all(clf, rows)
        all_scores[clf.name] = scores
        r = evaluate(clf.name, scores, latencies, rows)
        r["hard_cases"] = hard_case_recall(rows, scores, DEFAULT_THRESHOLD)
        results["classifiers"].append(r)

    write_outputs(results, rows, all_scores)

    print()
    print(
        f"{'Classifier':<12} {'Precision':>9} {'Recall':>7} {'F1':>6} "
        f"{'Accuracy':>9} {'Latency':>10}"
    )
    for r in results["classifiers"]:
        d = r["default"]
        print(
            f"{r['classifier']:<12} {d['precision']:>9} {d['recall']:>7} {d['f1']:>6} "
            f"{d['accuracy']:>9} {r['latency_ms']['mean']:>8}ms"
        )
    print(f"\nResults written to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
