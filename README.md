# AI-Firewall

Backend prototype of an AI-driven firewall. You store ordered security policies, submit network connections, and get
`allow`, `alert` or `block` for each one. Every decision is written to an audit file.

This is version 1 of two. Anomaly scoring arrives in version 2.

## How to run

You need [uv](https://docs.astral.sh/uv/). It installs Python and the packages.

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

'{"conditions": [{"field": "destination_port", "operator": "==", "value": "443"}, {"field": "source_ip", "operator": "==", "value": "192.168.1.10"}], "action": "block"}' |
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
| `app/policies.py` | Policies in memory and in `policies.json` |
| `app/connections.py` | Connections in memory |
| `app/audit.py` | Writes `auditing.json` |
| `app/main.py` | Startup, shutdown, body limits, error answers |

- **First match wins.** Policies are checked in the order they were created. All conditions of a policy must match.
- **No match means `block`.**
- **One spelling.** IP addresses and protocols are changed to a standard form before they are compared, so
  `::ffff:192.168.1.10` does not bypass a rule for `192.168.1.10`.
- **Policies** are saved to a temporary file that then replaces `policies.json`. A crash never leaves half a file.
- **Audit** lines are written in batches every 200 ms, so a request never waits for the disk. When the file cannot be
  written, the decisions wait in memory and every connection gets `block` until writing works again.
- **JSON files, no database.** One process on one machine is enough for this prototype.
- **Logs** are JSON lines on stdout, one per decision.

## Anomaly scoring

Not there yet: `anomaly_score` is always `null` in version 1. The scoring settings in `config.yaml` are checked but not
used. Version 2 adds a simulated random score, and `allow` becomes `alert` when the score is above 0.8.

## Limitations

- After a restart, older connections are not found by `GET /connections/{id}`. Their lines stay in `auditing.json`.
- No authentication. For this reason the service listens on `127.0.0.1` only.
- One process only: policies and connections are kept in its memory.
- Memory and `auditing.json` grow with every connection; nothing is deleted automatically.
- A crash can lose the decisions of about the last 200 ms.
- The speed target of 1000 requests per second is not measured.
