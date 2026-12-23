SPEC: AI-driven firewall backend (v1: policy decisions, no AI scoring yet)

> **Scope of this version: cycle v1 only.** The approved plan builds the app in three cycles. This
> document specifies v1: the APIs, policy decisions, YAML config, `policies.json`, `auditing.json` and
> logs. Tests, code and review are held to v1. Anything in the table below is **deferred, not missing**.
>
> | Deferred | Arrives in | What v1 does instead |
> |---|---|---|
> | FR-4 (random score, timeout, reuse) | v2 | `anomaly_score` is always `null`; no scorer code |
> | FR-7 (escalate to `alert` above 0.8) | v2 | a matched `allow` policy gives `allow` |
> | FR-9, NFR-2 (100 AI calls/s, unscored action) | v2 | no connection is blocked for "not scored" |
> | Measuring NFR-1 and NFR-3 (`scripts/load.py`) | v2 | the request path is built for the target, not measured |
> | FR-8 after a restart, connection part of NFR-4 | v3 | after a restart, older connection ids return 404; their lines stay in `auditing.json` |
>
> Seams kept for later: `anomaly_score` is `number or null` in every response and record; the
> `POST /connections` handler is `async`, so v2 can await a scorer; each audit line holds everything
> v3 needs to rebuild a connection; the YAML file already has all the FR-13 keys.

## Contract

One service, `firewall` (Python), at the workspace root. It stores security policies, decides `allow`, `alert`
or `block` for each submitted connection, and writes each decision to an audit file.

| File | Responsibility |
|---|---|
| `main.py` | Loads `config.yaml`, starts uvicorn on `127.0.0.1:8000`. Command: `uv run main.py` |
| `config.yaml` | All settings with their default values and a short comment for each |
| `app/main.py` | `create_app()`, startup and shutdown, error handlers, body limit middleware; module-level `app` |
| `app/api.py` | The routes |
| `app/models.py` | Request, response and stored shapes, and the validation of IP, port, protocol, timestamp |
| `app/config.py` | `Settings`, `load_settings()` |
| `app/engine.py` | Pure decision functions: no I/O, no state |
| `app/policies.py` | `PolicyStore`: ordered list in memory plus `policies.json` |
| `app/connections.py` | `ConnectionStore`: dictionary in memory |
| `app/audit.py` | `AuditLog`: batched append to `auditing.json` |
| `app/logs.py` | JSON log lines on stdout |

Python names that the tests may import (everything else is internal):

```python
# app/config.py
class ConfigError(Exception): ...            # the message says what is wrong
class Settings(BaseModel): ...               # fields in "Data Model"; every field has a default
    policies_path: Path                      # property, resolved as described in "Data Model"
    audit_path: Path                         # property
def load_settings(path: Path) -> Settings    # missing file -> defaults; bad file -> ConfigError

# app/main.py
def create_app(settings: Settings | None = None) -> FastAPI
    # None: Path("config.yaml") in the working directory is loaded at startup (in the lifespan)
app: FastAPI                                 # = create_app(); importing it reads no file

# app/engine.py
def matches(policy: Policy, connection: ConnectionIn) -> bool
def decide(connection: ConnectionIn, policies: Sequence[Policy]) -> Evaluation
    # Evaluation.decision, .matched_policy (id or None), .reason, .matched (one bool per policy, in order)

# app/models.py
ConnectionIn, PolicyIn, Policy, Condition    # pydantic models with the fields in "API Contract"
```

Stores are created in the lifespan, so tests use `with TestClient(create_app(settings)) as client:`.

Layout: single service, so the root is the service folder. `app/` stays flat. `docs/`, `factory/` and
`data/` are not service folders.

## Constraints

- One process, one event loop, on one local machine (NFR-8). No database.
- Peak 1000 requests/s on `POST /connections` with no 5xx; no inbound rate limit (NFR-1).
- Under 100 policies and under 1 million stored connections (NFR-4). These are sizing numbers, not enforced.
- `destination_port`: 1-65535. `protocol`: `TCP` or `UDP`, any letter case. IPv4 and IPv6 (FR-3).
- Request body: at most 65,536 bytes; 65,537 gets 413 (NFR-6). Body read time: at most 10 s.
- Audit batch: written every 200 ms, so a crash loses less than the allowed 1 s when the disk works (NFR-4).
- Evaluating a connection reads no file (NFR-9).
- Python 3.12+, FastAPI, pydantic, uvicorn, PyYAML, uv. Dev: pytest, httpx, ruff, mypy, types-PyYAML (NFR-8).
- No authentication, no metrics endpoint (NFR-6, NFR-7).

### Assumptions

- A `timestamp` needs a time zone (`Z` or an offset). The firewall does not guess one.
- Extra fields on a connection are ignored and not stored. Extra fields on a policy or a condition get 422,
  because ignoring one (for example `"enabled": false`) would store a rule the user did not mean.
- IP addresses are stored and returned in standard form (`2001:DB8::1` becomes `2001:db8::1`).
- The audit's `matched` flag is worked out for every policy, also after the first match.
- When the audit is failing, `matched_policy` still shows the first match (same rule as FR-4 for unscored).
- Host and port are fixed in the root `main.py`; FR-13 does not list them. For another port:
  `uv run uvicorn app.main:app --port 9000`.
- v1 checks the scoring keys in `config.yaml` but does not use them. The comments in the file say so.

## Acceptance Scenarios

### Examples

1. Given an empty service, when the brief's policy is posted without `policy_id`, then 201 with a new GUID
   `policy_id`, the same conditions and `action: block` (FR-1).
2. Given that policy, when the brief's connection is posted, then 200 with a GUID `connection_id`,
   `decision: block`, `anomaly_score: null` and `matched_policy` = that policy's id (FR-3).
3. Given policies A then B, when `GET /policies` is called, then both are returned, A first (FR-2).
4. Given a matching `allow` policy before a matching `block` policy, then `allow`; in the other order, `block` (FR-5).
5. Given a matching `alert` policy, then `alert` (FR-5).
6. Given a decided connection, when `GET /connections/{id}` is called, then 200 with the request fields and the
   same decision, score and policy (FR-8).
7. Given one posted connection, within 2 seconds `auditing.json` has one line for it, with every policy marked
   matched or not (FR-12), and stdout has one JSON line with its id and decision (FR-10).
8. Given two policies, one deleted, when the app restarts, then only the other one is listed (FR-1, FR-2).
9. `GET /healthz` returns 200 (NFR-7).

### Boundaries

10. Ports 1 and 65535 are accepted; 0 and 65536 get 422.
11. A body of exactly 65,536 bytes is processed; 65,537 bytes gets 413.
12. No policies at all: `decision: block`, `matched_policy: null` (FR-6).
13. `conditions: []` gets 422; `in` with `[]` gets 422; `in` with one value works like `==`.
14. No `config.yaml`: the defaults are used. An empty `config.yaml`: the same (FR-13).
15. No `policies.json`: the service starts with no policies (FR-1).

### Traps

16. A client `policy_id` of `P-002` is ignored: the response has a new GUID (FR-1).
17. A policy with two conditions, only one true, does not apply (FR-5).
18. No policy matches: the decision is `block`, never the word `drop` (FR-6).
19. The policy value is the string `"443"`, the connection port is the number `443`: they match (FR-1).
20. `destination_port != "443"` matches port 80 and does not match port 443.
21. Protocol `tcp` matches a policy with `TCP`, and the other way round.
22. A policy on `192.168.1.10` also matches a connection from `::ffff:192.168.1.10`.
23. Deleting the matched policy does not change the stored connection (FR-8).
24. The same connection or the same policy sent twice makes two records with two ids (FR-1, FR-3).
25. Changing `config.yaml` while the service runs has no effect (FR-13).
26. After a restart in v1, an old connection id gets 404 and its audit line is still in the file.

### Invariants

27. A policy is used by the first connection sent after its 201; a deleted one is not used after its 204 (NFR-5).
28. A request that gets 4xx or 500 stores nothing: no policy, connection or audit line.
29. After any mix of parallel creates and deletes, `policies.json` is valid and equals `GET /policies`.
30. Every line in `auditing.json` is one complete JSON object, and each connection id appears once.

## Performance SLA

- Target (NFR-1, NFR-3): 1000 requests/s on `POST /connections`, p95 under 200 ms, no 5xx, one local process.
- **No performance test in v1.** The approved plan measures this with `scripts/load.py` in v2, not with the automated
  tests. Do not write one and do not report its absence as a defect.
- Input for the v2 load run: 1000 requests/s for 10 s, 100 policies with 2 conditions each.
- Time budget that v1 code must be built for: one CPU core gives 1 ms per request at 1000 requests/s. So the handler
  does no file access, evaluates the policies in one simple loop, and leaves building the audit JSON to
  the writer thread.
- Not measured yet: whether one Python process reaches 1000 requests/s on the user's machine. It is the main
  performance risk and v2 answers it.

## API Contract

All bodies are JSON. Every error the app returns on purpose has the shape `{"detail": ...}`: a text, or for field errors a
list of `{"loc": [...], "msg": "...", "type": "..."}`. The rejected input is never sent back.

| Method and path | Success | Errors |
|---|---|---|
| `POST /policies` | 201, the policy | 422, 413, 500 (cannot save) |
| `GET /policies` | 200, array of policies in insertion order (`[]` when none) | |
| `GET /policies/{policy_id}` | 200, the policy | 404 |
| `DELETE /policies/{policy_id}` | 204, no body | 404, 500 (cannot save) |
| `POST /connections` | 200, the decision | 422, 413 |
| `GET /connections/{connection_id}` | 200, the record | 404 |
| `GET /healthz` | 200, `{"status": "ok"}` | |

Any request can also get 413 (body too large) or 408 (body not received within 10 s). There is no update
endpoint: `PUT` and `PATCH` on a policy get 405 (FR-2).

**Policy request**

```json
{
  "conditions": [
    {"field": "destination_port", "operator": "==", "value": "443"},
    {"field": "source_ip", "operator": "in", "value": ["192.168.1.10", "192.168.1.11"]}
  ],
  "action": "block"
}
```

- `conditions`: at least one. All must match (AND).
- `field`: `source_ip`, `destination_ip`, `destination_port` or `protocol`.
- `operator`: `==` or `!=` with a string value; `in` with a non-empty list of strings.
- `value` must be valid for its field: an IP address, a port `"1"` to `"65535"`, or `TCP`/`UDP`. If not, 422:
  a `block` policy with a typing error would never match, and nobody would notice.
- `action`: exactly `allow`, `alert` or `block`, in lower case.
- `policy_id`: accepted and ignored, with any type.

**Policy response**: `policy_id` (GUID), `conditions` (values in standard form), `action`.

**Connection request**: the brief's five fields, all required.

**Connection response** (`POST`)

```json
{"connection_id": "6f1c...", "decision": "block", "anomaly_score": null, "matched_policy": "0b9e..."}
```

`matched_policy` is `null` when no policy matched.

**Connection record** (`GET`): the four fields above plus `source_ip`, `destination_ip`,
`destination_port`, `protocol` (upper case) and `timestamp`. `"2025-04-30T12:34:56Z"` comes back the same.

**Messages**: 404 `"Policy not found"` / `"Connection not found"`; 500 `"Policy change could not be saved"`;
413 `"Request body is larger than 65536 bytes"`; 408 `"Request body was not received in time"`;
422 for a body that is not JSON: any `detail`.

## Data Model

Storage is JSON files in the `DATA_DIR` folder (environment variable, default `data`). The folder is created at startup.

**Settings (`config.yaml`, FR-13)**: read once at startup. Unknown keys and wrong types are refused.

| Key | Type and range | Default | Used from |
|---|---|---|---|
| `policies_file` | non-empty text | `policies.json` | v1 |
| `audit_file` | non-empty text | `auditing.json` | v1 |
| `ai_calls_per_second` | integer, 1 or more | 100 | v2 |
| `ai_timeout_ms` | integer, 1 or more | 100 | v2 |
| `score_reuse_seconds` | integer, 0 or more | 60 | v2 |
| `alert_threshold` | number, 0 to 1 | 0.8 | v2 |
| `unscored_action` | `allow`, `alert`, `block` | `block` | v2 |

A relative file path is placed inside `DATA_DIR`; an absolute one is used as it is. Both settings pointing to the same
file is refused.

**`policies.json`**: a JSON array of `{"policy_id", "conditions", "action"}` in insertion order.

- In memory: an immutable tuple. Readers take the current tuple and never see a half-made change.
- Create or delete, inside one `threading.Lock`: build the new tuple; write all of it to `policies.json.tmp` in the same
  folder; flush and `os.fsync`; `os.replace` over `policies.json`; only then replace the tuple in memory; respond.
- Any `OSError`: delete the temp file if possible, keep the old tuple, log an error, return 500.
- These routes are plain `def`, so FastAPI runs them in its thread pool and the disk never stops the event loop.
- Load: UTF-8 (a BOM is accepted), each item checked with the same rules as the API, duplicate `policy_id` refused.

**Connections**: a dictionary in memory from id to record (`dataclass(frozen=True, slots=True)`, to keep memory low). In v1
it is lost on restart. This limits the service to one process.

**`auditing.json` (FR-12)**: one JSON object per line, UTF-8, `\n` line ends, only appended.

```json
{"connection_id": "6f1c...", "recorded_at": "2026-12-23T12:00:00.123456Z",
 "source_ip": "192.168.1.10", "destination_ip": "10.0.0.5", "destination_port": 443, "protocol": "TCP",
 "timestamp": "2025-04-30T12:34:56Z", "anomaly_score": null, "decision": "block",
 "matched_policy": "0b9e...", "reason": "policy",
 "policies": [{"policy_id": "0b9e...", "action": "block", "matched": true}]}
```

(One line in the file.) `reason` says what decided: `policy`, `no_match`, or `audit_unavailable`; v2 adds one for unscored
connections. `policies` lists every policy that existed at that moment, in order.

How writing works:

- The handler adds an entry to a list in memory: the record, the policy tuple it used, and the list of matched flags.
  It does not build JSON.
- One background task wakes every 200 ms. If there are entries, it takes them all and, in a worker thread, opens the file
  for append, writes the lines, flushes, calls `os.fsync` and closes the file. The file is not kept open between batches.
- On any exception the entries go back to the front of the list, in order, and the audit is marked **failing**.
  If the file had grown, the next try first cuts it back to its size before the failed write, so no line is
  doubled or cut in half. A file is never cut in any other case.
- While failing, it tries every 200 ms, also with no entries. The first success marks it **working**.
- The state change is logged once: an error when it starts failing, an info line when it works again.
- Startup makes one such write with no entries, which creates the file. If this fails, the service starts in the
  failing state. If the file does not end with `\n` (a crash cut the last line), a `\n` is added first.
- Shutdown: signal the task to stop, wait for it, then do one last write. Do not cancel the task in the middle of a write.

## Invariants

| Always true | Enforced by |
|---|---|
| Memory and `policies.json` hold the same policies in the same order | one lock around the whole change; memory changes only after `os.replace` |
| `policies.json` is never half-written | temp file, `fsync`, `os.replace` |
| One evaluation uses one fixed list of policies | immutable tuple, read once per request |
| Audit lines are never mixed or doubled | one writer task, whole batches, cut back after a failed write |
| No decision other than `block` while the audit is failing | the handler reads the audit state after `decide` and before it stores the decision |
| Response, `GET` and audit line agree | all three come from the same frozen record |
| Ids are unique | `uuid.uuid4()` made by the service; never taken from the client |
| Stored policies are always valid | the same pydantic model checks API input and the file at startup |

## Security

- **Trust boundary**: everything in an HTTP request is untrusted. `config.yaml` and `policies.json` belong to the operator, but
  are still checked at startup.
- **No authentication** (accepted by the user). To limit the risk, the root `main.py` listens on `127.0.0.1` only.
- **Bypass by another spelling** (letter case, IPv6 forms, IPv4-mapped IPv6): both sides are changed to the
  same standard form before comparing.
- **Large, slow or deeply nested bodies**: 64 KB limit counted on the bytes received, not only on `Content-Length`; 10 s
  to receive; nesting errors give 422.
- **Log injection**: log lines are made with a JSON encoder, so a new line in a value is escaped.
- **Path tricks**: ids in URLs are only dictionary keys. They are never used in a file path.
- **YAML**: `yaml.safe_load` only.
- **Fail closed**: no match, or a failing audit, gives `block`.
- **Not blocked (known limitation)**: anyone who reaches the port can add an `allow` policy, or fill memory and
  disk with connections.

## Input variants

Checklist used: `crud-api.md`. (`proxy.md` does not fit: the service gets descriptions of connections, not traffic. Its
rows on encodings and address forms are included.)

| Input | Variant | Rule that handles it |
|---|---|---|
| Any body | empty, not JSON, invalid UTF-8, text after the JSON, very deep nesting, integer with thousands of digits | 422 |
| Any body | array, text or `null` instead of an object | 422 |
| Any body | `Content-Type` that is not JSON (`text/plain`, form) or missing | 422 |
| Any body | over 64 KB, with `Content-Length` or chunked | 413 |
| Any body | duplicate JSON keys | known limitation: the last one wins; the policy response shows what was stored |
| Any body | `NaN`, `Infinity`, or a lone surrogate (`"\ud800"`) in a value or a key | 422, never 500: the error body does not repeat the input and is ASCII-escaped JSON |
| IP | IPv6 in upper case or long form | changed to the short lower-case form |
| IP | IPv4-mapped IPv6 (`::ffff:1.2.3.4`) | changed to the IPv4 address |
| IP | number, leading zeros (`010.0.0.1`), spaces, host name, zone (`fe80::1%eth0`), CIDR | 422 |
| Port (connection) | `"443"`, `443.5`, `443.0`, `true`, `null`, negative, 0, 65536 | 422: must be a JSON integer in range |
| Port (policy value) | `443` as a number, `"0443"`, `" 443"`, `"+443"`, full-width digits, `"0"`, `"65536"` | 422: ASCII digits, no leading zero, in range |
| Protocol | `tcp`, `Udp` | changed to upper case |
| Protocol | `ICMP`, `" TCP"`, empty | 422 |
| Timestamp | with an offset (`+02:00`) | accepted, the offset is kept |
| Timestamp | no time zone, date only, a number, digits in a string (`"1714"`), not a real date | 422: must be text starting `YYYY-MM-DDT`, with a zone |
| Timestamp | far past or future | accepted: the brief sets no limit |
| Connection | extra field | ignored |
| Policy | `policy_id` of any type | ignored |
| Policy | other extra field; `timestamp` as a condition field; unknown operator; `Block` | 422 |
| Policy value | list with `==` or `!=`; text with `in`; empty list | 422 |
| Policy value | the same value twice in `in`; the same condition twice | accepted, no effect |
| Id in a URL | unknown, malformed, deleted, upper case | 404: only the exact id the service returned is found |
| `config.yaml` | bad YAML, unknown key, wrong type (`"100"`, `true`), out of range, a list at the top | the service does not start |
| `config.yaml` | duplicate key | known limitation: the last one wins |
| `policies.json` | missing | no policies |
| `policies.json` | empty file, cut JSON, UTF-16, bad policy, duplicate id, a folder with that name | the service does not start |

## Paths

| Path | Steps | Time limit | Failure modes |
|---|---|---|---|
| Startup | config, data folder, policies, audit check | none (local files) | FM-1, FM-2, FM-3, FM-10 |
| Every request | receive the whole body (up to 64 KB), then route it | 10 s to receive the body | FM-4, FM-5 |
| `POST /connections`, success | validate, read tuple, decide, store, queue the audit entry, log, respond | no waiting step in v1 | FM-8, FM-9, FM-12 |
| `POST /connections`, invalid | validate, respond 422 | none | FM-6, FM-7 |
| `POST /policies`, `DELETE /policies/{id}` | validate or look up, lock, write the file, change memory, respond | none on the disk write | FM-13, FM-14 |
| `GET` by id, not found | look up, 404 | none | FM-15 |
| Audit writer | every 200 ms: write a batch; on error keep it and try again | none on the disk write | FM-9, FM-10, FM-11 |
| Shutdown | finish open requests, last audit write | none | FM-16 |

A disk write that never returns is a known limitation: policy changes wait, and audit entries stay in memory. `POST
/connections` and all reads still answer.

If the client disconnects before the body is complete, nothing is stored. If it disconnects later, the decision stays.

## Failure Modes

All of these are v1. Triggers use the public API, the data folder, or replace `os.fsync` / `os.replace`, so
`app/audit.py` and `app/policies.py` must use `import os` and call them as `os.fsync(...)` and `os.replace(...)`.
"Broken data folder" means: rename the `DATA_DIR` folder while the service runs; rename it back to repair it.

**FM-1: Bad config file** (FR-13)
- Trigger: start with a `config.yaml` that has, one at a time: invalid YAML, `unknown_key: 1`, `ai_timeout_ms: "100"`, `alert_threshold: 1.5`, `unscored_action: drop`.
- Expect: the process ends with a non-zero exit code, the output names the problem (for a key, its name), and the port never answers. `load_settings` raises `ConfigError`.

**FM-2: Broken `policies.json` at startup** (FR-1)
- Trigger: start with `policies.json` containing, one at a time: nothing (0 bytes), `[{"policy_id":`, and a policy with action `drop`.
- Expect: the service does not start, the output names the file, and the file content is unchanged.

**FM-3: Policies lost or reordered by a restart** (FR-1, FR-2, NFR-4)
- Trigger: create A, B, C; delete B; stop; start again with the same `DATA_DIR`.
- Expect: `GET /policies` returns A then C, equal to the original responses.

**FM-4: Body over the limit** (NFR-6)
- Trigger: `POST /connections` with 65,537 bytes, once with `Content-Length` and once chunked without it.
- Expect: 413 both times; nothing stored; the next normal request works.

**FM-5: Body that never finishes**
- Trigger: a raw socket sends headers with `Content-Length: 100` and only 10 bytes, then waits.
- Expect: 408 or a closed connection within 15 s; `GET /healthz` answers during the wait.

**FM-6: Hostile JSON turns into a 500** (NFR-6)
- Trigger: `POST /connections` and `POST /policies` with, one at a time: `NaN` as the port or the action, a key `"\ud800"` in the policy, 30,000 nested `[`, bytes `\xff\xfe`, an integer of 5,000 digits.
- Expect: 422 each time; nothing stored; the service keeps answering.

**FM-7: Invalid field accepted** (FR-1, FR-3)
- Trigger: each 422 row of "Input variants" for connections and policies.
- Expect: 422; `GET /policies` unchanged; no new line in `auditing.json` after 1 s.

**FM-8: Policy bypassed by another spelling** (FR-5)
- Trigger: `block` on source `192.168.1.10` and protocol `TCP`, followed by an `allow` policy that matches everything else (`destination_port != "1"`); send source `::ffff:192.168.1.10` with protocol `tcp`. Same for a policy on `2001:DB8:0::1` and source `2001:db8::1`.
- Expect: `block` with the id of the `block` policy.

**FM-9: Audit cannot be written while running** (FR-12)
- Trigger: with a matching `allow` policy, break the data folder, post a connection, wait until posts change (up to 2 s), post more, repair the folder.
- Expect: the later connections get 200 with `block` and `matched_policy` still set, never a 5xx. After the repair, `allow` returns within 2 s. The file then has one line for every connection, in order; the forced ones have `reason: audit_unavailable`.

**FM-10: Audit file not writable, or cut, at startup** (FR-12)
- Trigger: (a) `auditing.json` is a folder; (b) `auditing.json` ends with `{"connection_id": "abc` and no new line.
- Expect: (a) the service starts, and connections get `block` even with a matching `allow` policy; (b) the old bytes are kept, and the next record is on its own complete line.

**FM-11: Failed write leaves doubled or partial lines** (FR-12)
- Trigger: make `os.fsync` raise `OSError` once, after the lines have been written to the file, then work again; three connections are waiting.
- Expect: the three connections appear exactly once each, in order, and every line is valid JSON.

**FM-12: Many requests at once** (FR-12, NFR-5)
- Trigger: 500 `POST /connections` from 50 parallel clients while another client creates and deletes policies.
- Expect: 500 responses with 200 and 500 different ids; within 2 s `auditing.json` has 500 valid lines, and each line agrees with its response on decision and `matched_policy`.

**FM-13: Parallel policy changes lose an update** (FR-2)
- Trigger: 50 `POST /policies` at the same time; then delete 25 of them at the same time, while 25 more are created.
- Expect: 50 policies remain; `policies.json` is valid and equals `GET /policies` in content and order.

**FM-14: `policies.json` cannot be written** (FR-1, FR-2)
- Trigger: make `os.replace` raise `OSError`; send one create and one delete.
- Expect: 500 for both, with a `detail` text; `GET /policies` and the file are unchanged; after the fault is removed, a new create gets 201.

**FM-15: Unknown, malformed or already deleted id** (FR-2, FR-8)
- Trigger: `GET` and `DELETE /policies/{id}` and `GET /connections/{id}` with a random GUID, `abc` and `P-002`; the same `DELETE` twice.
- Expect: 404, never 422 or 500; the second delete gets 404.

**FM-16: Decisions lost on a clean stop** (NFR-4)
- Trigger: post 20 connections and stop the app at once, in under 200 ms.
- Expect: all 20 lines are in `auditing.json`; after a restart the file still has them, and new lines are added after them.

**FM-17: Log flood or broken log lines** (FR-10)
- Trigger: keep the data folder broken for 2 s (about 10 failed writes), then repair it.
- Expect: one error line for the failure and one info line for the recovery, not one per try. Every line the app logs on stdout is valid JSON.

Deferred, so not tested in v1. v2: scorer error or timeout, the 100/s cap (100 and 101 calls), scores of exactly 0, 0.8 and 1, old reused
scores, overload. v3: skipping a cut line on reload, deleted audit file, slow startup with a large file.

## Scaling

- First limit: the one CPU core that runs Python. The event loop parses, validates, evaluates and logs each request. Fix, if v2
  measures a problem: fewer log lines per request, then several processes. Several processes need shared storage, which is
  out of scope.
- Second limit: disk volume. With 100 policies an audit line is about 10 KB, so 1000 requests/s is about 10 MB/s. Writing in batches
  keeps this to about 5 `fsync` calls per second.
- Memory: grows with every connection; no expiry (accepted, NFR-4). While the audit is failing, waiting entries also stay in memory
  with no limit. The matched flags and shared policy tuple keep each entry small. Known limitation.
- v2 adds the 100/s AI limit, which becomes the tightest limit for new connections; the plan answers it with score reuse and the
  unscored action.

## Deployment

- Install: `uv sync`. Run: `uv run main.py` (from the repository root, `http://127.0.0.1:8000`).
- Also works: `uv run uvicorn app.main:app --port <port>`. The factory's checks use this one.
- Checks: `uv run pytest`, `uv run ruff check .`, `uv run mypy .`
- Environment: `DATA_DIR` (default `data`). No other variable.
- `pyproject.toml`: dev tools in `[dependency-groups] dev`; no build system (the project is not a package);
  pytest gets `pythonpath = ["."]` and `testpaths = ["tests"]`.
- Startup failure: config and policy errors are written as one clear log line that names the file or key, and the process ends with
  a non-zero code. The root `main.py` loads the config before it starts the server.
- Logs (FR-10): `logs.py` sets one JSON handler on the current `sys.stdout` for the app and uvicorn loggers, again on each startup.
  Fields: `time`, `level`, `event`, plus event data. One `connection_decided` line per connection with `connection_id`, `decision`,
  `reason`, `matched_policy`. The uvicorn access log is off: it would double the output. With the `uvicorn` command, a
  few lines before startup keep uvicorn's own format.
- No Docker and no Kubernetes: DEPLOY is local and the user accepted no containers (NFR-8).
- NFR-10: after the cycle, the code is committed to `dev`, pushed, and a pull request to `master` is opened. This happens outside the app.
- FR-11: `README.md` has how to run, design and decisions, anomaly scoring (v1: not there yet, arrives in v2), limitations, and
  curl examples for every endpoint in two forms, bash and Windows PowerShell (`curl.exe`).
