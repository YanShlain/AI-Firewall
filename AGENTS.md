# AI-Firewall

Backend prototype of an AI-driven firewall. It checks submitted network connections against ordered policies and decides
`allow`, `alert` or `block`.

## Current version: v2, the last planned cycle

- v1: APIs, policy decisions, YAML config, `policies.json`, `auditing.json`, logs.
- v2: random scores, alert above 0.8, 100 AI calls/s, unscored action, score reuse.
- After v2: rejected requests audited, `alerts.json`, Claude scores or random ones (`use_ai_score`), optional policy `name`.
- Dropped by the user: reload of connections after a restart, and the load script.

Keep the suite under 50 tests and fast: no test waits for a timeout or starts a load.

The v1 design is in `docs/ai-firewall/design.md`, the tasks in `docs/ai-firewall/workplan.md`,
the decisions in `docs/DESIGN.md`.

## Stack

Python 3.12+, FastAPI, pydantic, PyYAML, uv, pytest. JSON files, no database, no Docker, one process.

## Layout

- `main.py`: loads `config.yaml`, starts the server
- `app/`: the service (`app.main:app`); `engine.py` holds the decision rules
- `tests/`: pytest tests
- `data/`: created at runtime, not in git (`DATA_DIR` changes the folder)

## Commands

- Install: `uv sync`
- Run: `uv run main.py` (http://127.0.0.1:8000)
- Test: `uv run pytest`
- Lint: `uv run ruff check .`
- Type-check: `uv run mypy .`

## Rules

- All code is typed; mypy and ruff pass.
- The storage layer enforces the invariants: one lock around each policy change, atomic file replace, one audit writer. Never check first and
  write later without the lock.
- All input is validated on the server. Bad input gets 422, never 500.
- Secrets come from environment variables only, never from `config.yaml`, code or logs. Tests never call the real AI.
- `POST /connections` does not access files.
- When in doubt, fail closed: `block`.
- Tests are acceptance criteria. Do not weaken, skip or delete them to make code pass.
- Follow karpathy-guidelines: state assumptions, simplest code that meets the requirement, nothing speculative, small changes.
