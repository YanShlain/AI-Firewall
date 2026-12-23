DECISION: ACCEPT
TITLE: AI-driven firewall backend
KIND: backend
DIFFICULTY: hard
DOMAIN: crud-api
LANGUAGE: python
STACK: Python 3.12+, FastAPI, pydantic, uv, pytest, YAML config, JSON files (policies.json, auditing.json), no database, logs to stdout
SERVICES: firewall:python
STORAGE: json
DEPLOY: local

## Original brief

See [brief.md](brief.md).

## Brief trace

| Brief sentence | Covered by |
|---|---|
| I want the following task will be done in the MVP cycles. | NFR-10 |
| The code should be written in Python with uv and FastAPI. | NFR-8 |
| Log will be written to stdout. | FR-10 |
| Ask me everything you need until you will be 100% confident what need to be done | context |
| AI FW Engineering Task / Time Expectation and Scope | context |
| This task is designed to take 2–3 hours. | context |
| You are not expected to build a full production system. | context |
| Instead, focus on delivering a meaningful and functional prototype. | context |
| We recommend spending your time on: | context |
| Designing clear logic for connection evaluation and policy enforcement | FR-5, FR-6, FR-7 |
| Handling the AI anomaly scoring in a way that reflects real-world constraints | FR-4, FR-9, NFR-2 |
| Making thoughtful architectural decisions and clearly explaining them | FR-11 |
| Don't get stuck on a boilerplate. | context |
| Feel free to use in-memory storage, simulated AI scores, or simplified setups. | FR-4, NFR-4 |
| You're encouraged to write concise, expressive code and prioritize impactful areas over polish. | context |
| Overview: build a backend prototype for an AI-driven firewall. | FR-3, FR-4, FR-5 |
| This service will analyze network connections, apply defined security policies, integrate AI-based anomaly detection, and determine real-time security actions (allow, alert, block). | FR-3, FR-4, FR-5, FR-6, FR-7 |
| Objectives: your prototype must: | context |
| Provide APIs to submit network connection data | FR-3 |
| Provide APIs to define and manage security policies | FR-1, FR-2 |
| Evaluate connections using defined security policies | FR-5 |
| Evaluate connections using AI-based anomaly scoring (simulated or external) | FR-4 |
| Decide security actions (allow, alert, block) based on combined evaluation results | FR-5, FR-6, FR-7 |
| Handle scalability and robustness under simulated heavy traffic | FR-9, NFR-1, NFR-3 |
| Basic Networking Terms (destination IP, source IP, port, protocol) | context |
| POST /connections – Submit connection data (request example, 200 response example) | FR-3 |
| POST /policies – Define security policies (request example, 201 Created) | FR-1 |
| GET /connections/{id} – Retrieve connection decision details | FR-8 |
| Decision Logic: for every new connection: | context |
| Obtain anomaly score from AI service. | FR-4 |
| Evaluate connection against policies in insertion order. | FR-5 |
| Apply action of the first matched policy. | FR-5 |
| If no policies match, default to drop. | FR-6 |
| Anomaly Exception: if anomaly_score > 0.8 and no policy explicitly blocks or alerts, escalate decision to alert. | FR-7 |
| AI Anomaly Scoring: choose one of the following approaches: | context |
| Simulated Scoring (Recommended): a simple function that generates realistic random scores (0 to 1). | FR-4 |
| External AI Integration (Advanced, Optional), documented and justified. | FR-4 (not chosen) |
| AI scoring service limit: 100 requests/sec | NFR-2, FR-9 |
| System must handle peaks up to 1000 requests/sec | NFR-1 |
| Bonus: Policy caching, connection persistence, graceful degradation under load | NFR-9, NFR-4, FR-9 |
| Expected Deliverables: to help us understand your thinking and evaluate your approach, please include the following: | context |
| Working Code: a Python-based implementation of the backend service | NFR-8 |
| README: how to run, design and decisions, anomaly scoring, limitations | FR-11 |
| Example Requests: curl commands or Postman collection for each API endpoint | FR-11 |
| Tests: unit or integration tests that demonstrate correctness | FR-11 |

## Clarifications

| # | Question | Answer | Source |
|---|---|---|---|
| 1 | What does a connection get when the AI cannot score it? | "Make it configurable from the configuration yaml file that will be loaded at the beginning. If from some reason connection cannot be scored it should be blocked. Decisions per each connection should be stored in the dedicated auditing.json file with all the necessary information, e.g. connection, final decision, status of each relevant policies." | user |
| 2 | No policy matches and the score is above 0.8: drop or alert? | Drop. "You have an answer in the decision logic section: 4. If no policies match, default to drop." | user |
| 3 | What does the response say for "drop"? | "drop = block" | user |
| 4 | What are the MVP cycles? | Option A (three cycles). "I want the code pushed to github and committed to the dev branch after each cycle. The main branch is master + PR. Do not wait for my approval and proceed to the next step" | user |
| 5 | What does "manage" policies include besides create? | Option A: list, get one, delete | user |
| 6 | What happens when a policy id already exists? | "The ID generated by the application, use GUID for it." | user |
| 7 | Which condition operators? | Option C: `==`, `!=` and `in` with a list of values | user |
| 8 | How is the anomaly score produced? | "Random" (simulated random score) | user |
| 9 | Which GitHub repository should the code go to? | "Public repository, call it AI-Firewall" | user |
| 10 | (Sent after the open questions were shown again; meaning asked in row 15.) | "The first version is without AI" | user |
| 11 | A connection cannot be scored but a policy matches: which wins? | From v2, a connection with no score gets the YAML setting (`block` by default), whatever the matched policy says | default (user accepted) |
| 12 | May a score be reused for the same source IP, destination IP, port and protocol? | Yes, for 60 seconds, set in the YAML file | default (user accepted) |
| 13 | What if the client sends a `policy_id`? | "no client IDs": it is ignored and a GUID is always generated | user |
| 14 | What can the YAML file change? | "YAML setting that defaults to block": numbers, paths and the action for unscored connections | user |
| 15 | What does "The first version is without AI" mean? | v1 decides by policies only, `anomaly_score: null`, no block for "not scored"; the random score arrives in v2 | default (user accepted) |
| 16 | Who merges the `dev` to `master` pull request? | The pull request is opened for the user, who merges it; work continues on `dev` | default (user accepted) |
| 17 | Which policies go into each audit record? | Every policy, marked matched or not, plus the one that decided | default (user accepted) |
| 18 | `auditing.json` cannot be written: what happens? | Answer `block` and log an error | default (user accepted) |
| 19 | Targets and defaults table, rows 1-21 | "Defaults": all rows accepted (listed under Assumptions). The SQLite storage row is replaced by rows 20-22 | default (user accepted) |
| 20 | Where are policies stored? | "Policies should be stored in policies.json for simplicity." | user |
| 21 | Is a database needed, or are JSON files enough? | "Should be no SQLite. What for do you need it?" JSON files, no database | user |
| 22 | How are policies and connections kept without a database? | Policies: ordered list in memory, saved to `policies.json`, rewritten on each create or delete, loaded at startup (from v1). Connections: a dictionary in memory, on disk only in the JSON audit file `auditing.json`, rebuilt from it at startup (v3). Accepted: memory use and startup time grow with the number of connections; if `auditing.json` is deleted, older connections are not found after a restart | default (user accepted) |
| 23 | "Can the main be in the main folder?" | A small `main.py` in the repository root loads `config.yaml` and starts the server (`uv run main.py`); `app/main.py` stays and creates the FastAPI app | default (user accepted) |
| 24 | "What be the file/folder structure?" | The structure shown in plan.md; file names inside `app/` and `tests/` may be finalized in the design step | default (user accepted) |

## Requirements

Three cycles (NFR-10). The requirements describe the finished app. In v1 there is no scoring yet:
`anomaly_score` is `null`, policies alone decide, and no connection is blocked for "not scored".
FR-4, FR-7 and FR-9 arrive in v2. Policies and audit records are on disk from v1; connections are reloaded after a
restart (NFR-4) from v3.

### Functional

- **FR-1**: `POST /policies` stores a policy (`conditions`, `action` = `allow`, `alert` or `block`). The application always generates `policy_id` as a GUID. Policies are saved in order to `policies.json`, written before the response, and loaded at startup.
  - Works when: the brief's example -> 201 Created with the policy and a new GUID `policy_id`; after a restart the policy is still there, in the same order.
  - Fails safely when: unknown field, operator or action, or no conditions -> 422, nothing stored; `policies.json` cannot be written -> 500, the policy list does not change; `policies.json` is not readable JSON or holds a bad policy at startup -> the service does not start and prints why; a missing file -> no policies.
  - Edge cases: a `policy_id` sent by the client is ignored; conditions use `source_ip`, `destination_ip`, `destination_port` or `protocol` (not `timestamp`); operators are `==`, `!=`, `in` (list of values); values are strings as in the brief (`"443"`); the same policy sent twice makes two policies.
- **FR-2**: Policies can be listed, read one by one and deleted. There is no update; a policy is changed by delete and create.
  - Works when: create two policies, list them -> both, in insertion order; delete one, restart -> it stays deleted.
  - Fails safely when: unknown or malformed `policy_id` on get or delete -> 404; `policies.json` cannot be written on delete -> 500, the policy stays.
  - Edge cases: delete twice -> the second gets 404; a delete while connections are evaluated; many creates and deletes at once leave a valid file.
- **FR-3**: `POST /connections` evaluates a connection and returns 200 with `connection_id` (GUID), `decision` (`allow`, `alert` or `block`), `anomaly_score`, `matched_policy`.
  - Works when: the brief's example against a matching `block` policy -> `decision: block` and that policy's id in `matched_policy`.
  - Fails safely when: bad IP, port, protocol or timestamp, or a missing field -> 422, nothing stored.
  - Edge cases: ports 1-65535 (0 and 65536 are rejected); IPv4 and IPv6; protocol `TCP` or `UDP` in any letter case; no policy matched -> `matched_policy: null`; the same connection sent twice makes two records.
- **FR-4**: Each connection gets a simulated random anomaly score from 0 to 1, mostly low, about 5% above 0.8. The simulated scorer takes 20-50 ms and has a 100 ms timeout. A score is reused for 60 seconds for the same source IP, destination IP, port and protocol.
  - Works when: a scored connection -> a number between 0 and 1; the same four values again within 60 seconds -> the same score, with no new scoring call.
  - Fails safely when: the scorer errors, times out or is over its limit -> `anomaly_score: null`, and the decision is the YAML setting for unscored connections (default `block`), whatever policy matched.
  - Edge cases: exactly 0, 0.8 and 1; a reused score older than 60 seconds is not used; `matched_policy` still shows the first matched policy of an unscored connection.
- **FR-5**: Policies are evaluated in insertion order; the first match sets the action. A policy matches only when all its conditions match.
  - Works when: an `allow` policy before a `block` policy, both matching -> `allow` (when the score is 0.8 or lower).
  - Fails safely when: only some conditions of a policy match -> the policy does not apply.
  - Edge cases: no policies at all; a policy added between two requests applies to the second.
- **FR-6**: If no policy matches, the decision is `block` (the brief's "drop"), at any score.
  - Works when: no match and score 0.1 -> `block`; no match and score 0.95 -> `block`.
  - Fails safely when: the policy list is empty -> `block`.
  - Edge cases: `matched_policy` is `null`; an unscored connection follows the unscored setting (FR-4).
- **FR-7**: If `anomaly_score` is above the alert threshold (default 0.8) and the matched policy is `allow`, the decision is `alert`.
  - Works when: matched `allow` policy and score 0.92 -> `alert`.
  - Fails safely when: matched `block` policy and score 0.99 -> stays `block`.
  - Edge cases: score exactly 0.8 does not escalate; a matched `alert` policy stays `alert`; no match stays `block` (FR-6).
- **FR-8**: `GET /connections/{id}` returns the request fields, `connection_id`, `decision`, `anomaly_score` and `matched_policy`.
  - Works when: the id from `POST /connections` -> 200 with the same decision, score and policy.
  - Fails safely when: unknown or malformed id -> 404.
  - Edge cases: a read right after the write; the matched policy was deleted later -> the record does not change; after a restart (from v3) the record is rebuilt from `auditing.json`; if that file was deleted, or the record was never written to it, -> 404.
- **FR-9**: The service keeps answering when traffic is above the scorer's limit; connections it cannot score get the unscored action (FR-4).
  - Works when: 1000 connections in one second -> all get a decision.
  - Fails safely when: the scorer is down -> every connection that needs a new score gets the unscored action (default `block`), with a warning in the log.
  - Edge cases: a burst of exactly 100 and 101 scoring calls in one second.
- **FR-10**: Logs are structured lines on stdout.
  - Works when: one submitted connection -> a log line with its id and decision.
  - Fails safely when: a scorer error -> a warning log line, no crash.
  - Edge cases: under overload, warnings must not flood the output.
- **FR-11**: The delivery has a README (run, design and decisions, anomaly scoring, limitations), example curl commands for every endpoint, and tests.
  - Works when: a new user follows the README -> the service starts and the examples work.
  - Fails safely when: the service is not running -> the README says how to start it first.
  - Edge cases: examples work in Windows PowerShell and in bash.
- **FR-12**: Every decision is recorded in `auditing.json`, one JSON object per line, appended: the connection, the anomaly score, the final decision, every policy marked matched or not matched, and the policy that decided.
  - Works when: one submitted connection -> one record with its `connection_id`, input fields, score, decision and policy statuses.
  - Fails safely when: the file cannot be written -> an error is logged and later connections get `block` until writing works again (writes are batched, so the error shows after the failed write).
  - Edge cases: an unscored connection (the record says why); no policies; many requests at once must not mix lines; after a restart the file is kept and appended to; a half-written last line after a crash is skipped with a warning when connections are reloaded (v3); no rotation.
- **FR-13**: Settings are read from a YAML file once, at startup: AI calls per second (default 100), AI timeout (100 ms), score reuse time (60 s), alert threshold (0.8), action for unscored connections (default `block`; `allow`, `alert` or `block`) and file paths. The other decision rules are fixed.
  - Works when: change a setting in the file, restart -> the new value is used.
  - Fails safely when: invalid YAML, unknown key or bad value -> the service does not start and prints why.
  - Edge cases: missing file -> built-in defaults; a change while running has no effect.

### Non-functional

- **NFR-1**: Handles peaks of 1000 requests per second on `POST /connections`, one local process, with no 5xx. No inbound rate limit.
- **NFR-2**: Never more than 100 AI scoring calls in any 1-second window (with the default setting).
- **NFR-3**: p95 under 200 ms on `POST /connections` at 1000 requests per second on one local machine, checked with a load script.
- **NFR-4**: Policies (`policies.json`), audit records and connections (both in `auditing.json`) survive a clean restart, with no database; a crash may lose the last 1 second of records. Connections are reloaded from v3. Under 100 policies and under 1 million stored connections; no automatic expiry. Memory use and startup time grow with the number of connections.
- **NFR-5**: A policy or connection is visible to the next request after its response.
- **NFR-6**: Request bodies over 64 KB are rejected with 413; invalid input gets 422. Authentication: not required.
- **NFR-7**: `/healthz` returns 200. Metrics endpoint: not required.
- **NFR-8**: Python 3.12+, FastAPI, pydantic, managed with uv, tested with pytest; runs locally with `uv run main.py` from the repository root (`app.main:app` also starts), no Docker, no database.
- **NFR-9**: Evaluating policies does not read a file on each connection (in-memory policy cache).
- **NFR-10**: Built in three MVP cycles: v1 APIs, policy decisions, YAML config, `policies.json`, `auditing.json`, logs; v2 random scores, 100/s limit, unscored action, score reuse, load script; v3 reload of connections from `auditing.json`, plus remaining bonus items. After each cycle the code is committed to `dev` and pushed to the public GitHub repository `AI-Firewall`, and a pull request to `master` is opened for the user to merge. No wait for approval between cycles.

## Assumptions

- Peak is 1000 requests/s on one local process, with no 5xx.
- p95 latency is under 200 ms at peak, checked with a load script.
- At most 100 scoring calls/s; scorer timeout 100 ms; simulated delay 20-50 ms.
- Scores are random, mostly low, about 5% above 0.8.
- Under 100 policies and under 1 million stored connections; no expiry, no audit file rotation.
- Data survives a clean restart; a crash may lose the last 1 s. An audit write error affects later requests.
- Each response is visible to the next request; the same connection sent twice makes two records.
- No authentication; invalid input gets 422; body limit 64 KB.
- No inbound rate limit; only AI calls are limited.
- Observability is `/healthz` and logs on stdout; no metrics endpoint.
- Stack is Python 3.12+, FastAPI, pydantic, uv, pytest.
- No database. Policies are in `policies.json`; connections are in memory and on disk only in `auditing.json`.
- Memory use and startup time grow with the number of connections; if `auditing.json` is deleted, older connections are not found after a restart.
- Runs locally with `uv run main.py`, one process; no Docker.
- All conditions of a policy must match (AND).
- Protocols are `TCP` and `UDP`, any letter case.
- IPv4 and IPv6; ports 1-65535.
- Conditions use `source_ip`, `destination_ip`, `destination_port`, `protocol`; at least one; a policy is changed by delete and create.
- `auditing.json` holds one JSON object per line, appended.
- `GET /connections/{id}` returns the request fields and the decision; a malformed id gets 404.
- Invalid YAML, unknown key or bad value stops the startup; a missing file uses the built-in defaults.
- No endpoint to list connections; limits are per process.
- `docs/ai-firewall/` is committed to the public repository (the user was told and did not object).

## Notes

- The unscored action applies to every connection with no score, also when no policy matches. With the default (`block`) this changes nothing. If the setting is `allow` or `alert`, an unscored connection with no matching policy gets that value, not `block`.
- A client `policy_id` is ignored, so a test that expects the brief's `P-002` back will not get it.
- The repository `AI-Firewall` is public. Anything committed, including `docs/`, can be read by anyone.
- The brief has one line addressed to the builder ("Ask me everything you need..."). It matches the normal question round.
- answers-1.md contains workflow instructions (push to GitHub after each cycle, do not wait for approval). They are recorded as the user's answer (NFR-10). Commits, pushes and pull requests happen outside the app; the factory's checks do not verify them.
- answers-2.md, answers-3.md and answers-4.md contain orchestrator notes. answers-3.md lists what "Defaults" accepted and answers-4.md what "Update the plan" accepted; those lists are the source of the "default (user accepted)" rows.
- Not asked, added with the move to JSON files, correct if wrong: a broken `policies.json` stops the startup (like a broken config file); a failed write of it gives 500 and no change; a half-written last audit line is skipped on reload.
- With up to 100 policies listed in each record, `auditing.json` can reach several GB at 1 million connections, so startup in v3 can be slow. Name this under known limitations in the README.
- The launch prompt of this round still says "Storage: sqlite"; answers-4.md is newer and replaces it.
