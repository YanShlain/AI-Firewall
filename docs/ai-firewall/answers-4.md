Changes to the plan. The user's messages, verbatim and in order:

1. (quoting the plan's Storage line) "Policies should be stored in policies.json for simplicity."
2. "What be the file/folder structure?"
3. "Can the main be in the main folder?"
4. "Should be no SQLite. What for do you need it?"
5. "Update the plan"

(Orchestrator note, not the user's words. Message 5 accepted this proposal, shown to the user:
- No SQLite and no database. This replaces row 12 of the targets table.
- Policies: ordered list in memory, saved to `policies.json`, rewritten on each create or delete, loaded at startup. In v1, so policies survive a restart from v1.
- Connections: a dictionary in memory, used by `GET /connections/{id}`. On disk they exist only in `auditing.json` (one line appended per decision). At startup the app rebuilds them from `auditing.json`; this arrives in v3.
- Accepted trade-offs: memory use and startup time grow with the number of connections; if `auditing.json` is deleted, older connections are not found after a restart.
- Cycles: v1 APIs, policy decisions, YAML config, `policies.json`, `auditing.json`, logs. v2 random scores, 100/s limit, unscored action, score reuse, load script. v3 reload of connections from `auditing.json`, plus remaining bonus items.
- A small `main.py` in the repository root loads `config.yaml` and starts the server: `uv run main.py`. `app/main.py` stays and creates the FastAPI app, because the factory's checks start `app.main:app`.
- Folder structure: root `main.py`, `config.yaml`, `pyproject.toml`, `uv.lock`, `README.md`, `AGENTS.md`, `CLAUDE.md`; `app/` with `main.py`, `api.py`, `models.py`, `config.py`, `engine.py`, `policies.py`, `connections.py`, `audit.py`, `logs.py`, `scorer.py` (v2); `tests/` with `test_engine.py`, `test_policies_api.py`, `test_connections_api.py`, `test_config.py`, `test_audit.py`, `test_scorer.py` (v2), `test_persistence.py`; `scripts/load.py` (v2); `data/` created at runtime and git-ignored, with `policies.json` and `auditing.json`; `docs/`. The file names inside `app/` and `tests/` are a suggestion that the design step may finalize.

Correction: the skipped items in plan.md were accepted by the user, not by an interviewer. Please word them that way.)
