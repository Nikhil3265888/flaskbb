# FlaskBB-Guard: AI-based toxicity detection for FlaskBB

FlaskBB-Guard is a plugin for the [FlaskBB](https://github.com/flaskbb/flaskbb) forum.
It checks every new or edited post for toxic language (insults, threats, obscenity,
identity hate) with a pre-trained AI model and reports toxic posts to the moderators.

It **never hides or deletes a post**: it files a normal FlaskBB report, and a human
moderator makes the final decision.

Author: Nikhil Mudavath (CN7021 Advanced Software Engineering, University of East London)

## Features

| Feature | Description |
|---|---|
| Automatic checking | Every saved post (new or edited) is scored after it is saved |
| AI classifier | [`unitary/toxic-bert`](https://huggingface.co/unitary/toxic-bert), run locally on the CPU |
| Keyword fallback | A fast keyword classifier is used if the AI libraries are not installed or the AI is switched off |
| Moderator reports | Posts at or above the threshold are reported by a system account, **ToxicityBot**, with the label and score as the reason (for example `Toxicity Detection: insult (94%, toxic-bert classifier)`) |
| No duplicate reports | A post is not reported again while its previous report is still open |
| Score history (FR8) | Every score, safe or toxic, is stored in the `toxicity_scores` table for evaluation |
| Scan existing posts (FR7) | `flaskbb guard scan` checks posts written before the plugin was installed |
| Admin settings | On/off switch, threshold, AI on/off, staff exemption, all in the FlaskBB admin panel |
| Fail-open | If the classifier fails, the post is still published and the error is logged |

## How it works

```
Post saved ──> flaskbb_event_post_save_after hook (Observer)
                  │
                  ▼
        ToxicityDetectionService ── settings (flaskbb_config)
           │            │
           │            ├─> ToxicityScore row   (every post)
           │            └─> Report by ToxicityBot (score >= threshold)
           ▼
   ToxicityClassifier (Strategy)
      ├─ TransformerClassifier  (toxic-bert, AI)
      └─ KeywordClassifier      (baseline / fallback)
```

* The plugin uses FlaskBB's **pluggy hooks**, so FlaskBB's own code is not changed
  (microkernel / plugin architecture).
* Classifiers share one interface (**Strategy pattern**), so the AI model and the
  keyword list can be swapped and compared.
* The AI model is **loaded once and preloaded** in the background when the web
  server starts (with a lock so it is never loaded twice). This reduced the time to
  check a post from about 6.5 s to about 40 ms.

## Installation

From the root of a FlaskBB checkout (see `project-docs/SETUP.md` for the full setup):

```
uv pip install -e "plugins/flaskbb-plugin-guard[ai]"
uv run --no-sync flaskbb db upgrade guard@head
```

* `[ai]` installs `transformers` and `torch`. Leave it out to use only the keyword
  classifier. The model (about 440 MB) is downloaded the first time it is used.
* The second command creates the `toxicity_scores` table.

Then enable the plugin in **Management → Plugins** if it is not already enabled.

## Settings

**Management → Settings → FlaskBB-Guard (Toxicity Detection)**

| Setting | Default | Meaning |
|---|---|---|
| Enable toxicity detection | On | Check new and edited posts automatically |
| Report threshold (%) | **50** | Posts scoring at or above this are reported |
| Use the AI model (toxic-bert) | On | Off = keyword classifier |
| Skip moderators and administrators | On | Staff posts are not checked |

The default threshold of 50 was chosen from the evaluation below: it raised recall from
0.70 (at 80) to 0.85 while precision stayed above 0.9. A false positive only creates a
report for a moderator to review, so catching more toxic posts was prioritised.

## Scanning existing posts (FR7)

```
uv run --no-sync flaskbb guard scan --dry-run   # show what would be reported, change nothing
uv run --no-sync flaskbb guard scan             # score posts and report toxic ones
```

Options: `--rescan` also re-checks posts that already have a score; `--limit N` checks at
most N posts. Only posts without a stored score are checked by default, so the scan can
be run again safely.

## Evaluation

`evaluation/evaluate.py` compares both classifiers on 120 labelled forum posts
(60 toxic, 60 safe, including 50 deliberately hard cases):

| Classifier (threshold 0.5) | Precision | Recall | F1 | Mean latency |
|---|---|---|---|---|
| Keyword | 0.737 | 0.467 | 0.571 | 0.02 ms |
| toxic-bert | 0.911 | 0.850 | 0.879 | 39 ms |

```
uv run --no-sync python plugins/flaskbb-plugin-guard/evaluation/evaluate.py
```

Results, a threshold sweep and an F1 chart are written to `project-docs/evaluation/`.

## Development

```
uv run --no-sync pytest plugins/flaskbb-plugin-guard/tests -n0          # plugin tests
RUN_AI_TESTS=1 uv run --no-sync pytest plugins/flaskbb-plugin-guard/tests -n0   # include real-model tests
uv run --no-sync python plugins/flaskbb-plugin-guard/scripts/after_metrics.py  # metrics vs baseline
```

On Windows PowerShell, set the variable with `$env:RUN_AI_TESTS = "1"` first.

| Folder | Contents |
|---|---|
| `flaskbb_guard/` | Plugin code: hooks and settings (`__init__.py`), service, classifiers, model, migration |
| `tests/` | Unit, integration and CLI tests (the real-model tests are skipped unless `RUN_AI_TESTS=1`) |
| `evaluation/` | Labelled dataset and evaluation script |
| `scripts/` | PostgreSQL smoke test (used in CI) and the after-metrics script |

Continuous integration (`.github/workflows/guard.yml`) runs on every push and pull
request: plugin tests with an 80% coverage gate and the full FlaskBB regression suite,
a PostgreSQL 17 integration test, and ruff and bandit checks.

## Privacy and ethics

* Post text is processed **locally**; it is never sent to an external service.
* The bot only **reports**; moderators decide. This limits the harm of false positives.
* AI toxicity models can be biased, for example against posts that mention identity
  groups. Moderators should keep this in mind when reviewing reports.

## Licences

* FlaskBB-Guard: BSD-3-Clause (the same licence as FlaskBB).
* `unitary/toxic-bert` model: Apache-2.0.
