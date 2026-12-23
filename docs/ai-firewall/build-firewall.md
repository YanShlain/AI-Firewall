STATUS: READY

# Build: firewall, v1, round 1

## What was built

Everything in the workplan's `firewall` task: `main.py`, `config.yaml`, `app/`, `pyproject.toml`, `uv.lock`, `.gitignore`,
`README.md`. No v2 or v3 code, no containers.

## Where each invariant and failure mode is handled

| Failure mode | Where |
|---|---|
| FM-1 bad config | `app/config.py:50` (`load_settings`), `main.py:17` (exit code 1), `app/main.py:98` (with the `uvicorn` command) |
| FM-2 broken `policies.json` | `app/policies.py:20` (`_load`), `app/main.py:98` |
| FM-3 policies after a restart | `app/policies.py:20`, `app/policies.py:64` |
| FM-4 body over the limit | `app/main.py:46` |
| FM-5 body that never finishes | `app/main.py:40`, `app/main.py:53` |
| FM-6 hostile JSON | `app/main.py:74`, `app/main.py:81` |
| FM-7 invalid field | `app/models.py:28-65` (values), `app/models.py:86` (conditions) |
| FM-8 other spelling | `app/models.py:28`, `app/models.py:47` |
| FM-9 audit fails while running | `app/api.py:73`, `app/audit.py:78` |
| FM-10 audit file bad at startup | `app/audit.py:61`, `app/audit.py:101` |
| FM-11 doubled or partial lines | `app/audit.py:96` |
| FM-12 many requests at once | `app/api.py:67` (one frozen record), `app/audit.py:71` (one writer) |
| FM-13 parallel policy changes | `app/policies.py:38` |
| FM-14 `policies.json` not writable | `app/policies.py:74`, `app/policies.py:79`, `app/api.py:39`, `app/api.py:60` |
| FM-15 unknown id | `app/api.py:49`, `app/api.py:57`, `app/api.py:106` |
| FM-16 clean stop | `app/audit.py:64` |
| FM-17 log flood | `app/audit.py:84`, `app/logs.py:16` |

## Decisions and trade-offs

- `reason` is `audit_unavailable` only when the failing audit changed the decision to `block`. If a policy or "no match" already
  gave `block`, that reason stays.
- `NaN` or a lone surrogate inside an **ignored extra field** of a connection gives 200, not 422. design.md has two rows that
  meet here ("extra field: ignored" and "`NaN` or lone surrogate: 422"). Nothing from that field is stored. In all
  real fields, and in policies, it gives 422.
- The 408 answer closes the connection. The 413 answer does not, because closing early can lose the answer on Windows.
- With the `uvicorn` command, a startup error gives our one clear line, and then uvicorn's own line with the traceback.
- If the audit is still failing at a clean stop, the waiting decisions are lost. The error was already logged.
- mypy skips `factory/`: it holds a copy of the tests, and two modules named `conftest` stop `mypy .`.

## Local check results

- `ruff check .`, the gate's ruff command rules, `mypy .` and `mypy --strict app tests`: pass.
- Whole suite, run once: 54 passed in 12.6 s. After it, one line was shortened in `app/config.py`; the `config` tests were run again: 8 passed.
- The real `main.py` with the real `config.yaml` starts and answers, **on port 8917 instead of 8000**. On this machine Docker
  Desktop already listens on `0.0.0.0:8000`, and it was left alone. So the fixed port 8000 itself was not tried.
- All README examples (bash and Windows PowerShell) were run on that server and work.
- By hand: a body of exactly 65,536 bytes gives 200; `text/plain`, form and missing `Content-Type` give 422; `PUT` gives 405.
- Speed was not measured (v2).
