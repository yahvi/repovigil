# Repo Health Checker (PS-07)

First-pass repository health & configuration scanner for developers, reviewers, and faculty.
Inspects a local project folder or public GitHub repository URL and produces a prioritized review report with evidence, reviewer recommendations, and downloadable outputs — without executing repository code or reading `.env` file contents.

## Features

- **Dual Scan Modes**: Scan a local project directory or a public GitHub repository via the GitHub REST API (`https://github.com/owner/repo`).
- **Core Repository Checks**:
  - **Documentation**: Detects root `README` variants (`README.md`, `README.rst`, `README.txt`, etc.), checks non-empty status, and inspects common sections locally.
  - **Licence**: Detects `LICENSE` / `LICENCE` variants case-insensitively at the repository root.
  - **Ignore Configuration**: Checks root `.gitignore` and identifies common ignore rules (`.env`, `__pycache__/`, `venv/`, `node_modules/`, `*.log`).
  - **Large File Detection**: Flags regular files exceeding a configurable MiB threshold (default `1 MiB`) and excludes irrelevant build/cache/venv folders while reporting exclusions transparently.
  - **`.env` Path & Git Tracking Checks**: Detects `.env` and `.env.*` paths (excluding `.env.example` / `.env.sample` / `.env.template` templates) without ever reading file contents, and compares against `git ls-files` / `HEAD` (or the GitHub tree) to separate Git-tracked exposures from untracked local files.
  - **Test Availability**: Detects `tests/` directories, Python/JS test files, and test configuration files (presence only; does not execute tests).
- **Intelligent Prioritization & Review Note**: Ranks findings (`Critical`, `High`, `Medium`, `Low`, `Info`) with path evidence and generates a concise **Repository Review Note** with suggested next actions.
- **CLI & Streamlit Web Dashboard**: Run from the terminal or interactively in the browser with downloadable JSON, CSV, HTML, and plain-text reports.

## Project Structure

- `web_app.py` & `web/` — Dark obsidian & acid-lime glassmorphic web UI (stdlib HTTP server + HTML/CSS/JS)
- `app.py` — Streamlit web dashboard
- `repocheck.py` — Command-line interface (`text`, `json`, `csv`, `html`)
- `scanner/` — Modular scanning, prioritization, and orchestration package
- `reports/` — Automatic review note and JSON/CSV/HTML/text report generators
- `utils/` — Input validation, safe directory traversal, and GitHub REST API client
- `checks.py`, `inventory.py`, `git_files.py`, `render.py` — Starter modules maintained for compatibility
- `samples/` — Bundled `good`, `bad`, and `messy` sample folders
- `tests/` — Automated `unittest` suite

## Setup & Usage

Python 3.10 or newer is required.

```sh
pip install -r requirements.txt
```

### Run the Web Dashboard (Recommended UI)

```sh
python web_app.py --open
```

### Run the Streamlit Dashboard (Alternative)

```sh
streamlit run app.py
```

### Run the CLI

```sh
python repocheck.py samples/good
python repocheck.py samples/bad --full
python repocheck.py samples/messy --threshold 1.0 --format json
python repocheck.py --github https://github.com/AiNexus-Club/Synapse_7
```

Exit codes: `0` for a completed scan, `1` for read/API problems, and `2` for invalid CLI arguments.

## Running Tests

```sh
python -B -m unittest discover -s tests
```
