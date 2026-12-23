# Plan

## Deliverable and layout

One Python service at the workspace root. No database.

```
Firewall/
  main.py          loads config.yaml, starts the server
  config.yaml
  pyproject.toml   uv.lock
  README.md        with curl examples
  AGENTS.md        CLAUDE.md
  app/
    main.py        creates the FastAPI app
    api.py         models.py     config.py     engine.py     policies.py
    connections.py audit.py      logs.py       scorer.py (v2)
  tests/
    test_engine.py            test_policies_api.py   test_connections_api.py
    test_config.py            test_audit.py          test_persistence.py
    test_scorer.py (v2)
  scripts/load.py (v2)
  data/            created at runtime, git-ignored: policies.json, auditing.json
  docs/
```

File names inside `app/` and `tests/` may be finalized in the design step.

## Architecture

- Startup: load `config.yaml` and `policies.json`; from v3 also rebuild the connections from `auditing.json`.
- `POST /connections`: validate, score (reuse, 100/s limiter, timeout), match policies in order, apply the rules, keep in memory, write the audit line, respond.
- Rules: no score -> the YAML setting (default `block`), also when no policy matches; no match -> `block`; matched `allow` with score above 0.8 -> `alert`.
- Policy engine: pure functions over an ordered policy list.
- Scorer: an interface with a random simulated implementation.
- Storage: policies are a list in memory, `policies.json` is rewritten on each create or delete. Connections are a dictionary in memory, used by `GET /connections/{id}`; on disk they are only in `auditing.json` (one line per decision, written in batches to keep up with 1000 requests/s).
- Accepted trade-offs: memory use and startup time grow with the number of connections; if `auditing.json` is deleted, older connections are not found after a restart.

## Build order (three MVP cycles)

1. v1: APIs, policy decisions (`anomaly_score: null`), YAML config, `policies.json`, `auditing.json`, logs.
2. v2: random scores, escalation above 0.8, 100/s limit, unscored action, score reuse for 60 s, load script.
3. v3: reload of connections from `auditing.json`, plus remaining bonus items.

After each cycle: commit to `dev`, push to the public GitHub repository `AI-Firewall`, open a pull request to `master` for you to merge. No wait for approval between cycles.

## Test strategy

Unit tests for matching and decision rules; API tests for each endpoint and error. Risk tests: the 100/s cap, scorer timeout and failure, a policy change during traffic, audit write failure, bad config file, broken or unwritable `policies.json`, data after a restart. Throughput and latency are measured with the load script, not by the automated tests.

## How to run

`uv sync`, `uv run main.py`, `uv run pytest`.

## Out of scope

Real packet capture or blocking, UI, real AI model, several server instances, reloading the config while running, updating a policy in place.

## Skipped

- Database: JSON files are enough for one process. accepted by the user
- Containers: the brief asks only for a local or script run. accepted by the user
- Authentication: not in the brief. accepted by the user
- Endpoint to list connections: not in the brief. accepted by the user
- Shared rate limit across processes: one process is enough for a prototype. accepted by the user
- Audit file rotation: prototype data is small. accepted by the user
- Automatic expiry of stored connections: not asked. accepted by the user
- Inbound rate limit: only AI calls are limited. accepted by the user
- Metrics endpoint: health and logs are enough for the demo. accepted by the user
