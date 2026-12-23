# Design decisions and trade-offs

- **A connection that cannot be scored is blocked by default** (FR-4, FR-9, FR-13, asked as High).
  - Chosen: `block`, set by a YAML setting loaded at startup.
    - Advantage: no unchecked traffic passes.
    - Disadvantage: when the AI is busy or down, normal traffic is blocked too.
  - Alternative: decide by policies only.
    - Advantage: traffic keeps flowing.
    - Disadvantage: unusual traffic is not flagged.

- **The unscored setting wins over the matched policy** (FR-4, asked as High).
  - Chosen: every connection with no score gets the setting.
    - Advantage: one clear rule.
    - Disadvantage: trusted traffic is blocked too when the AI is busy.
  - Alternative: the matched policy decides.
    - Advantage: trusted traffic keeps flowing.
    - Disadvantage: goes against "it should be blocked".

- **A score is reused for 60 seconds** (FR-4, asked as High).
  - Chosen: reuse for the same source IP, destination IP, port and protocol.
    - Advantage: far fewer blocks when traffic repeats.
    - Disadvantage: a score can be 60 seconds old.
  - Alternative: a new AI call for every connection.
    - Advantage: always fresh.
    - Disadvantage: about 9 of 10 connections are blocked at peak.

- **The YAML file changes numbers, paths and the unscored action** (FR-13, asked as High).
  - Chosen: the other decision rules are fixed.
    - Advantage: the config cannot break the main rules.
    - Disadvantage: a wrong unscored action can let unchecked traffic through.
  - Alternative: also load policies from YAML.
    - Advantage: rules are ready at start.
    - Disadvantage: two places define policies.

- **Every decision is written to `auditing.json`** (FR-12, asked with the first question).
  - Chosen: a dedicated file with the connection, final decision and status of each relevant policy.
    - Advantage: each decision can be explained later.
    - Disadvantage: more disk writes under heavy traffic.
  - Alternative: stdout logs only.
    - Advantage: simpler.
    - Disadvantage: no complete record per connection.

- **Each audit record lists every policy** (FR-12, asked as Medium).
  - Chosen: all policies, marked matched or not, one JSON object per line.
    - Advantage: full explanation of the decision.
    - Disadvantage: large records under heavy traffic.
  - Alternative: only the matching policies.
    - Advantage: small file.
    - Disadvantage: no view of why the others failed.

- **If the audit file cannot be written, connections are blocked** (FR-12, asked as Medium).
  - Chosen: `block` and log an error. Writes are batched, so this starts after the failed write.
    - Advantage: traffic is not allowed while the audit is broken.
    - Disadvantage: a disk problem stops all traffic.
  - Alternative: keep the normal decision.
    - Advantage: traffic keeps flowing.
    - Disadvantage: decisions are missing from the audit.

- **No matching policy means `block`, even with a high score** (FR-6, FR-7, asked as High).
  - Chosen: the brief's default "drop" wins over the alert escalation.
    - Advantage: a very suspicious connection is never treated more softly than a normal one.
    - Disadvantage: no separate alert for it.
  - Alternative: `alert` when the score is above 0.8.
    - Advantage: follows a literal reading of the anomaly rule.
    - Disadvantage: escalation would weaken the decision.

- **"drop" is returned as `block`** (FR-6, asked as High).
  - Chosen: three decision values: `allow`, `alert`, `block`.
    - Advantage: one word for one behavior.
    - Disadvantage: the word "drop" from the brief does not appear in responses.
  - Alternative: a fourth value `drop`.
    - Advantage: literal brief.
    - Disadvantage: two values that mean the same.

- **Three MVP cycles, the first without AI** (NFR-10, asked as High).
  - Chosen: policy logic with its files, then scoring and load handling, then reload of connections; push to `dev` after each cycle.
    - Advantage: working code early; progress is visible in GitHub.
    - Disadvantage: scoring and the load target come only in the second cycle.
  - Alternative: one version.
    - Advantage: fastest.
    - Disadvantage: nothing to review until the end.

- **The user merges the pull requests to `master`** (NFR-10, asked as Medium).
  - Chosen: a pull request is opened after each cycle; work continues on `dev`.
    - Advantage: `master` changes only after a review.
    - Disadvantage: `master` can be behind.
  - Alternative: merge without review.
    - Advantage: `master` is always current.
    - Disadvantage: nobody checks before the merge.

- **The code goes to a public GitHub repository, `AI-Firewall`** (NFR-10, asked as High).
  - Chosen: public.
    - Advantage: anyone can review it without an invitation.
    - Disadvantage: everything committed is visible to everyone.
  - Alternative: a private repository.
    - Advantage: only invited people can read it.
    - Disadvantage: each reviewer needs access.

- **Policies can be listed, read and deleted** (FR-2, asked as Medium).
  - Chosen: no update in place.
    - Advantage: insertion order stays simple.
    - Disadvantage: an edited policy moves to the end.
  - Alternative: add update in place.
    - Advantage: keeps the position.
    - Disadvantage: more code and tests.

- **The application generates ids as GUIDs** (FR-1, FR-3, asked as High).
  - Chosen: GUID created by the service; a `policy_id` from the client is ignored.
    - Advantage: one id format, no clashes between clients.
    - Disadvantage: the response does not keep the brief's `P-002`.
  - Alternative: accept the client's id when sent.
    - Advantage: the brief's example works as written.
    - Disadvantage: needs a rule for duplicates.

- **A policy can have a name** (asked by the user after v2).
  - Chosen: optional `name`, not used twice (409), returned as `matched_policy_name` next to the id.
    - Advantage: the brief's request and older `policies.json` files still work, and `matched_policy` stays the id.
    - Disadvantage: a policy can still have no name.
  - Alternative: a required name.
    - Advantage: every record is readable.
    - Disadvantage: the brief's own example would be rejected.

- **Condition operators are `==`, `!=` and `in`** (FR-1, asked as Medium).
  - Chosen: these three.
    - Advantage: simple and useful.
    - Disadvantage: no number ranges or IP ranges.
  - Alternative: also ranges and CIDR blocks.
    - Advantage: closer to real firewall rules.
    - Disadvantage: more validation and tests.

- **The anomaly score can be random** (FR-4, asked as Medium; `use_ai_score: false`).
  - Chosen: simulated random score.
    - Advantage: no keys or cost; the brief recommends it.
    - Disadvantage: the score says nothing about the connection.
  - Alternative: a real external AI service.
    - Advantage: real integration.
    - Disadvantage: slow, costs money, lower limits.

- **Claude can give the score** (brief: optional external AI, asked by the user after v2).
  - Chosen: `use_ai_score: true` with Claude Haiku 5.5 and the key from `ANTHROPIC_API_KEY`; `false` gives random scores.
    - Advantage: a score that depends on the connection, and one setting to run without a key.
    - Disadvantage: slower, billed per call, and IP addresses leave the machine.
  - Alternative: Claude always.
    - Advantage: one scorer.
    - Disadvantage: nobody can run the service without a key.

- **JSON files, no database** (FR-1, FR-8, NFR-4, raised by the user on the plan).
  - Chosen: policies in `policies.json`; connections in memory, saved only in `auditing.json`, written in batches.
    - Advantage: simple; the files are easy to read; one record of each connection on disk.
    - Disadvantage: memory and startup time grow with the number of connections; a deleted audit file loses the old ones; a crash may lose the last 1 second; only one process.
  - Alternative: SQLite.
    - Advantage: looks up old connections without loading all of them.
    - Disadvantage: one more storage format next to the audit file.

- **`main.py` in the repository root starts the app** (NFR-8, asked by the user).
  - Chosen: a small root `main.py` loads `config.yaml` and starts the server; `app/main.py` creates the app.
    - Advantage: one short command, `uv run main.py`.
    - Disadvantage: two files named `main.py`.
  - Alternative: only `app/main.py`.
    - Advantage: one entry point.
    - Disadvantage: a longer start command.

- **One local process, no Docker, no authentication** (NFR-6, NFR-8, confirmed in the targets table).
  - Chosen: run with `uv run`.
    - Advantage: simple to run and review.
    - Disadvantage: anyone who reaches the port can change policies.
  - Alternative: containers and API keys.
    - Advantage: closer to production.
    - Disadvantage: more work than the brief asks for.

- **Audit lines are written in batches every 200 ms by one background writer** (FR-12, NFR-1, NFR-4, design step).
  - Chosen: requests add to a list in memory; a failed batch is kept and tried again.
    - Advantage: requests never wait for the disk, and lines cannot mix.
    - Disadvantage: a crash loses the last batch; a long disk failure uses more and more memory.
  - Alternative: write each line before the response.
    - Advantage: no answered decision is missing from the file.
    - Disadvantage: up to 1000 disk writes per second.

- **Policies are an immutable list, changed under one lock** (FR-1, FR-2, NFR-5, NFR-9, design step).
  - Chosen: write a temp file, replace `policies.json`, then change memory.
    - Advantage: the file is never half-written, and readers need no lock.
    - Disadvantage: each change rewrites the whole file.
  - Alternative: append each change to a log file.
    - Advantage: small writes.
    - Disadvantage: harder to read, and needs clean-up code.

- **Policy values are checked against their field** (FR-1, design step).
  - Chosen: a bad IP, port or protocol in a condition gets 422.
    - Advantage: no policy that silently never matches.
    - Disadvantage: stricter than the brief says.
  - Alternative: store any text.
    - Advantage: less code.
    - Disadvantage: a typing error in a `block` policy lets traffic through.

- **Addresses and protocols are changed to one standard form** (FR-3, FR-5, design step).
  - Chosen: short lower-case IPv6, IPv4-mapped IPv6 as IPv4, upper-case protocol.
    - Advantage: another spelling cannot bypass a policy.
    - Disadvantage: `GET` may show an address written differently from the request.
  - Alternative: compare the text as sent.
    - Advantage: the simplest code.
    - Disadvantage: easy to bypass.

- **The whole request body is received before it is processed** (NFR-6, design step).
  - Chosen: a small middleware with a 64 KB limit and a 10 second limit.
    - Advantage: works for chunked bodies too, and stops slow clients.
    - Disadvantage: a little own code to maintain.
  - Alternative: check only the `Content-Length` header.
    - Advantage: one line.
    - Disadvantage: a chunked body has no such header and passes.

- **The server listens on `127.0.0.1` only** (NFR-6, NFR-8, design step).
  - Chosen: fixed address and port 8000 in the root `main.py`.
    - Advantage: with no authentication, other machines cannot change policies.
    - Disadvantage: another port needs the `uvicorn` command.
  - Alternative: listen on all addresses.
    - Advantage: easy to demo from another machine.
    - Disadvantage: anyone on the network can add an `allow` policy.

- **A connection over the AI limit is not queued** (FR-4, FR-9, v2).
  - Chosen: it gets `unscored_action` (default `block`) at once.
    - Advantage: answers stay fast, and nothing passes unchecked by default.
    - Disadvantage: when most connections at peak are different, most of them are blocked.
  - Alternative: wait for a free slot.
    - Advantage: more connections get a score in a short burst.
    - Disadvantage: at ten times the limit the queue grows until requests time out.
