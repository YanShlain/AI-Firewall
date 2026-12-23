# Briefing: AI-driven firewall, cycle v1

This is the first of three cycles. v1 decides by policies only. Random AI scores and the 100 calls per second limit come in
v2. Reloading connections after a restart comes in v3.

## The architecture I expect

- One Python process: FastAPI, one event loop, no database.
- Policies are an ordered, immutable list in memory. Each change rewrites `policies.json` before the response.
- For each connection, a pure function checks the policies in order. The first match decides; no match means `block`.
- The decision is kept in memory for `GET /connections/{id}`, and one line goes to `auditing.json`.
- Audit lines are written in batches every 200 ms by one background writer, so a request never waits for the disk.
- Settings come from `config.yaml`, once, at startup. A bad config or policy file stops the startup.
- Logs are JSON lines on stdout.

## Where it can fail

1. **The audit file cannot be written** (FM-9, FM-11). New connections get `block` until writing works again. Waiting lines
   are kept and written later. A failed write is cut back first, so no line is doubled or broken. Connections answered before the
   failure was seen keep their normal decision; that window is about 200 ms when the disk fails quickly.
2. **A policy is bypassed or never matches** (FM-7, FM-8). `tcp` and `TCP`, or `::ffff:192.168.1.10` and `192.168.1.10`, are the same
   thing written in two ways. Both sides are changed to one form before comparing. A policy with an invalid value is refused.
3. **Policy changes at the same time, or a failed save** (FM-13, FM-14). One lock covers the whole change. The file is replaced in one
   step, and memory changes only after that. If the save fails, the client gets 500 and nothing changes.

## What needs the most scrutiny in the generated code

- `app/audit.py`: the return of a failed batch, the cut back, and the last write at shutdown.
- `app/policies.py`: the order must be file first, memory second, all inside the lock.
- `app/models.py`: pydantic is generous by default. It can accept numbers as IP addresses or timestamps, and text as a port.
- Error handling: hostile JSON must give 422, not 500.
- The `POST /connections` handler must not touch a file.

## What is not proven yet

The target of 1000 requests per second with p95 under 200 ms is not measured in v1. The load script in v2 measures it. One Python
process has about 1 ms of CPU time per request at that rate, so this is the main open risk.
