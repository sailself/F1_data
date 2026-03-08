# Repository Guidelines

## Project Structure & Module Organization
`app/main.py` contains the FastAPI app, API routes, and background sync entry points. Frontend assets live in `app/static/`. Root-level scripts handle data workflows: `fetch_f1_data.py` downloads FastF1 session data, `analyze_f1_data.py` generates CSV/PNG analysis outputs, `fetch_season_data.py` extends season collection, and `db_manager.py` manages the SQLite database at `data/f1_data.db`. Tests live in `tests/`. Generated datasets, charts, and the database belong under `data/`; FastF1 cache files belong under `.fastf1-cache/` and should remain uncommitted.

## Build, Test, and Development Commands
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pytest -q
python fetch_f1_data.py --year 2025 --event "Mexico City Grand Prix" --session Race --store-db
python analyze_f1_data.py --session-dir data\2025_mexico_city_grand_prix_race
python verify_api.py
```
Use `uvicorn` for local API/frontend work, `pytest -q` for the automated suite, `fetch_f1_data.py` to create raw session exports, and `analyze_f1_data.py` to generate charts from an existing session directory. `verify_api.py` and `verify_new_features.py` are smoke-test helpers for database-backed and visual features.

## Coding Style & Naming Conventions
Follow the existing Python style: 4-space indentation, `snake_case` for functions and modules, `UPPER_CASE` for constants, and `CapWords` for classes. Keep new code type-hinted where practical, prefer `pathlib.Path` for file paths, and keep endpoint handlers thin by pushing reusable logic into helpers. No formatter or linter is configured in-repo, so match surrounding import grouping and keep changes PEP 8-aligned.

## Testing Guidelines
Use `pytest` with `fastapi.testclient.TestClient`, `pytest` fixtures, and `monkeypatch` for mocking Reddit, Ergast, or RSS calls. Name files and functions with the `test_*.py` / `test_*` pattern. Add or update tests for every API contract change and for data-processing branches that can fail on missing upstream fields. There is no enforced coverage threshold, so rely on targeted endpoint and transformation tests.

## Commit & Pull Request Guidelines
Git history currently uses Conventional Commit style (`feat: ...`); continue with prefixes such as `feat:`, `fix:`, `test:`, and `docs:`. Keep subjects imperative and concise. PRs should summarize behavior changes, list verification commands run, mention any sample session used for validation, and include screenshots when modifying `app/static/` UI or generated chart output.

## Configuration & Data Handling
Do not commit `.env`, `.venv/`, `.fastf1-cache/`, `.pytest_cache/`, or generated files under `data/`. External data sources are rate-limited and occasionally incomplete, so new integrations should fail gracefully and preserve existing cache/data when upstream requests are unavailable.
