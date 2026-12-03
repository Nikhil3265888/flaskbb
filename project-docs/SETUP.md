# Development setup (Windows)

How to run this fork of FlaskBB with the FlaskBB-Guard toxicity detection plugin on
Windows 10/11, using PowerShell. Run every command from the repository folder, one
line at a time.

## 1. Install the tools

| Tool | How to install | Check |
|---|---|---|
| Git | <https://git-scm.com/download/win> | `git --version` |
| uv (Python package manager) | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` | `uv --version` |
| PostgreSQL 17 | `winget install PostgreSQL.PostgreSQL.17` | `psql --version` |
| pgAdmin 4 (optional, to view the database) | installed with PostgreSQL | |

## 2. Get the code and install Python packages

```
git clone https://github.com/Nikhil3265888/flaskbb.git
cd flaskbb
uv python pin 3.13
uv sync --group dev --extra postgres
uv pip install -e "plugins/flaskbb-plugin-guard[ai]"
```

* Python **3.13** is used because some dependencies (for example pyyaml) have no
  ready-made Windows packages for newer Python versions yet.
* The plugin and the AI libraries are installed with `uv pip`. If you run
  `uv sync` again later, add `--inexact` (`uv sync --inexact`) so uv does not remove them.
  Use `uv run --no-sync ...` for the same reason.

## 3. Create the database

Open **SQL Shell (psql)** or run `psql -U postgres`, then (choose your own password):

```sql
CREATE USER flaskbb WITH PASSWORD 'choose-a-password';
CREATE DATABASE flaskbb OWNER flaskbb;
\q
```

## 4. Configure and install FlaskBB

```
uv run --no-sync flaskbb makeconfig
```

Open the new `flaskbb.cfg` and set the database line:

```
SQLALCHEMY_DATABASE_URI = "postgresql://flaskbb:choose-a-password@localhost:5432/flaskbb"
```

`flaskbb.cfg` contains secrets and is listed in `.gitignore`: **never commit it**.

```
uv run --no-sync flaskbb install
uv run --no-sync flaskbb db upgrade guard@head
```

`install` creates the tables and the admin account; the second command creates the
plugin's `toxicity_scores` table. A plugin with pending migrations is not loaded, so do
not skip it.

## 5. Run the forum

```
uv run --no-sync flaskbb run
```

Open <http://localhost:5000> and log in with the admin account. The AI model is
preloaded in the background; the log shows `toxic-bert classifier ready` when it is
loaded (the first time, the model is downloaded, about 440 MB).

* Settings: **Management → Settings → FlaskBB-Guard**
* Reports: **Management → Reports**
* Stop the server with **Ctrl + C**. If login fails after restarting, an old server may
  still be running: `Get-Process python | Stop-Process -Force`, then start again.

## 6. Everyday commands

| Task | Command |
|---|---|
| Plugin tests | `uv run --no-sync pytest plugins/flaskbb-plugin-guard/tests -n0` |
| FlaskBB regression tests | `uv run --no-sync pytest -n0` |
| Coverage | `uv run --no-sync coverage run -m pytest -n0` then `uv run --no-sync coverage report` |
| Lint and format | `uvx ruff check plugins/flaskbb-plugin-guard` and `uvx ruff format plugins/flaskbb-plugin-guard` |
| Security scan | `uvx bandit -r plugins/flaskbb-plugin-guard/flaskbb_guard -ll` |
| All pre-commit checks | `uvx pre-commit run --all-files` (run twice: the first run fixes files) |
| Scan existing posts | `uv run --no-sync flaskbb guard scan --dry-run` |
| Classifier evaluation | `uv run --no-sync python plugins/flaskbb-plugin-guard/evaluation/evaluate.py` |
| Metrics vs baseline | `uv run --no-sync python plugins/flaskbb-plugin-guard/scripts/after_metrics.py` |

Use `-n0` (run tests one at a time). With parallel workers on Windows, one FlaskBB
test (`test_ForRequest_denies_like_the_policy_it_wraps`) occasionally fails; it passes
when run alone and fails the same way without the plugin, so it is not caused by it.

## 7. Git workflow

```
git switch master
git pull
git switch -c feature/short-name
# ... make changes, run the tests and pre-commit ...
git add -A
git commit -m "Describe the change"
git push -u origin feature/short-name
```

Open the pull request with
`https://github.com/Nikhil3265888/flaskbb/compare/master...feature/short-name`
so it targets **this fork**, not the original FlaskBB repository. Merge only when all
CI checks are green, then `git switch master` and `git pull`.

## Project documents

| Folder | Contents |
|---|---|
| `project-docs/baseline/` | Metrics of the original FlaskBB before any change |
| `project-docs/design/` | UML diagrams (draw.io) and the changes made after tutor feedback |
| `project-docs/evaluation/` | Classifier evaluation results and F1 chart |
| `project-docs/after/` | Metrics after the enhancement and the before/after comparison |
| `plugins/flaskbb-plugin-guard/` | The plugin (see its `README.md`) |
