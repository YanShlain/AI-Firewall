# AI-Firewall

Backend prototype of an AI-driven firewall. You store ordered security policies, submit network connections, and get
`allow`, `alert` or `block` for each one. Every decision is written to an audit file.

Each connection also gets an anomaly score: a random one, or one from Claude when `use_ai_score` is `true` in `config.yaml`.

## How to run

You need [uv](https://docs.astral.sh/uv/). It installs Python and the packages.

`config.yaml` has `use_ai_score: false`: random scores, no key needed. For scores from Claude, see
[Claude as the AI service](#claude-as-the-ai-service).

```
uv sync
uv run main.py
```

The service listens on `http://127.0.0.1:8000`. API documentation: `http://127.0.0.1:8000/docs`.
For another port: `uv run uvicorn app.main:app --port 9000`.

Settings are in `config.yaml` and are read once at startup. Data is stored in the `data` folder; set the environment
variable `DATA_DIR` to use another folder.

Checks: `uv run pytest`, `uv run ruff check .`, `uv run mypy .`

## Examples: bash

```bash
curl http://127.0.0.1:8000/healthz

curl -X POST http://127.0.0.1:8000/policies -H "Content-Type: application/json" -d '{
  "name": "Block web from .10",
  "conditions": [
    {"field": "destination_port", "operator": "==", "value": "443"},
    {"field": "source_ip", "operator": "==", "value": "192.168.1.10"}
  ],
  "action": "block"
}'

curl http://127.0.0.1:8000/policies

curl -X POST http://127.0.0.1:8000/connections -H "Content-Type: application/json" -d '{
  "source_ip": "192.168.1.10",
  "destination_ip": "10.0.0.5",
  "destination_port": 443,
  "protocol": "TCP",
  "timestamp": "2025-04-30T12:34:56Z"
}'
```

Then use the ids from the answers:

```bash
POLICY_ID="paste a policy_id here"
CONNECTION_ID="paste a connection_id here"

curl http://127.0.0.1:8000/connections/$CONNECTION_ID
curl http://127.0.0.1:8000/policies/$POLICY_ID
curl -i -X DELETE http://127.0.0.1:8000/policies/$POLICY_ID
```

## Examples: Windows PowerShell

The body is piped into `curl.exe`, because Windows PowerShell removes the double quotes from a JSON argument.

```powershell
curl.exe http://127.0.0.1:8000/healthz

'{"name": "Block web from .10", "conditions": [{"field": "destination_port", "operator": "==", "value": "443"}, {"field": "source_ip", "operator": "==", "value": "192.168.1.10"}], "action": "block"}' |
  curl.exe -X POST http://127.0.0.1:8000/policies -H "Content-Type: application/json" -d "@-"

curl.exe http://127.0.0.1:8000/policies

'{"source_ip": "192.168.1.10", "destination_ip": "10.0.0.5", "destination_port": 443, "protocol": "TCP", "timestamp": "2025-04-30T12:34:56Z"}' |
  curl.exe -X POST http://127.0.0.1:8000/connections -H "Content-Type: application/json" -d "@-"
```

Then use the ids from the answers:

```powershell
$policyId = "paste a policy_id here"
$connectionId = "paste a connection_id here"

curl.exe "http://127.0.0.1:8000/connections/$connectionId"
curl.exe "http://127.0.0.1:8000/policies/$policyId"
curl.exe -i -X DELETE "http://127.0.0.1:8000/policies/$policyId"
```

## Design and decisions

| File | What it does |
|---|---|
| `app/api.py` | The routes |
| `app/models.py` | Shapes and validation |
| `app/engine.py` | The decision rules, as pure functions |
| `app/scorer.py` | Anomaly scores: random scores, call limit, timeout, reuse |
| `app/claude_model.py` | Anomaly scores from Claude |
| `app/policies.py` | Policies in memory and in `policies.json` |
| `app/connections.py` | Connections in memory |
| `app/audit.py` | Writes `auditing.json` and `alerts.json` |
| `app/main.py` | Startup, shutdown, body limits, error answers |

- **First match wins.** Policies are checked in the order they were created. All conditions of a policy must match.
- **No match means `block`.**
- **Policy name.** `name` is optional, up to 100 characters, and only for people: it never changes a decision.
  A name that another policy already has gets 409; upper and lower case count as different.
  Answers, `auditing.json`, `alerts.json` and the logs show it as `matched_policy_name`, next to the id in `matched_policy`; it is `null` when the policy has no name.
- **One spelling.** IP addresses and protocols are changed to a standard form before they are compared, so
  `::ffff:192.168.1.10` does not bypass a rule for `192.168.1.10`.
- **Policies** are saved to a temporary file that then replaces `policies.json`. A crash never leaves half a file.
- **Audit** lines are written in batches every 200 ms, so a request never waits for the disk. When the file cannot be
  written, the decisions wait in memory and every connection gets `block` until writing works again.
- **Rejected requests** (422 invalid, 409 policy name already used, 413 too large, 408 too slow) are in the audit too, for connections and policies:
  `"decision": "rejected"` with the errors and the first 2,000 bytes of the body.
- **Alerts**, from a policy, a high score or `unscored_action`, are stored in `alerts.json` too, with the same line as in
  `auditing.json`. If only `alerts.json` cannot be written, decisions go on and the alerts wait in memory.
- **JSON files, no database.** One process on one machine is enough for this prototype.
- **Logs** are JSON lines on stdout. Each request has a `request_received` line and, just before the answer is sent, a
  `response_ready` line with the status, the time and the final decision, tied by `request_id`. The level is INFO for `allow`,
  WARNING for `alert`, `block` and refused requests, and ERROR for a failure. Unhandled exceptions are logged with the traceback.
  `log_level: debug` in `config.yaml` also logs each full request (secret headers hidden) and each connection without a score.

## Anomaly scoring

`use_ai_score` in `config.yaml` chooses where scores come from: `true` for Claude, `false` for a simulated AI service.

The simulated service gives a random score from 0 to 1, mostly low, about 5% above 0.8, after 20-50 ms. The score says
nothing about the connection itself. Another model can be added as one async function from a connection to a number.

### Claude as the AI service

1. Create an API key at https://platform.claude.com/keys/api-keys and set it as the environment variable
   `ANTHROPIC_API_KEY`. The app never stores or logs it. A sign-in with `ant auth login` works too
   (ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart).
2. In `config.yaml`, set `use_ai_score: true`, and keep `scorer: claude` and `ai_timeout_ms: 3000`.
3. Start the service. Without a key it refuses to start.

Why Claude Haiku 5.5: the task is a short classification repeated many times, so a small, fast and cheap model fits. The answer
is forced into a schema with one number. `ai_model` changes the model.

What it costs you:

- A new connection waits for Claude, so it takes far longer than with the simulated scorer. Reused scores stay fast.
- Each call is billed, and the account's own rate limit can be lower than `ai_calls_per_second`.
- The IP addresses, port and protocol are sent to Anthropic.
- One connection alone says little about an attack. The score is a judgement of address, port and protocol, not a
  measurement.
- No automatic retry: a failed call gives `unscored_action`, and the log line `no_anomaly_score` says why.

How the score changes the decision, first rule that applies:

1. **No score**: `unscored_action` from `config.yaml` (default `block`), whatever the policies say.
2. **No policy matches**: `block`, at any score.
3. **An `allow` policy matches and the score is above `alert_threshold`** (0.8): `alert`.
4. Otherwise the first matching policy decides.

The AI service takes 100 calls per second, but the traffic can reach 1000 connections per second:

- **Hard limit.** Never more than `ai_calls_per_second` calls in any 1-second window.
- **Score reuse.** The same source, destination, port and protocol reuse a score for `score_reuse_seconds` (60). Equal
  connections that arrive together share one call.
- **No queue.** A connection over the limit gets `unscored_action` at once. At ten times the limit a queue would only grow
  until requests time out.
- **Failures** (an error, or no answer in `ai_timeout_ms`) are handled in the same way.

The `reason` in `auditing.json` says why there is no score: `unscored_over_limit`, `unscored_timeout` or `unscored_error`.

## Limitations

- **Speed is not measured.** The design aims at 1000 requests per second (no disk access in a request, policies in memory,
  batched audit writes, limited AI calls), but no load test was run.
- If most connections at peak are different, about 90% get no score and are blocked by default. `unscored_action: alert`
  lets them through with an alert, but also those that no policy allows.
- The simulated score is random, so its alerts have no meaning.
- After a restart, older connections are not found by `GET /connections/{id}`. Their lines stay in `auditing.json`, so
  loading them at startup would be the next step.
- `policy_id` is always generated. An id sent by the client is ignored, so the brief's `P-002` is not returned.
- No authentication. For this reason the service listens on `127.0.0.1` only.
- One process only: policies, connections, scores and the AI limit are kept in its memory.
- Memory grows with every connection, and `auditing.json` with every connection and rejected request; nothing is deleted
  automatically.
- A crash can lose the decisions of about the last 200 ms.
- Not covered by an automated test, to keep the suite fast: refusing to start with a broken `config.yaml` or
  `policies.json`, the 10 s limit for receiving a body, an audit file that fails while running, and the AI timeout.
