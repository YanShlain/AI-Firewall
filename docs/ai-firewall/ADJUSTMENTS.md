# Adjustments: ai-firewall

Every change after the first implementation: what changed, why it was needed, and why it was not right the first time.

## Slow tests removed (v1, after the gate passed)

- User: approved, 2026-12-23, "Leave out all the time consuming tests, such as time out, etc" and "Remove all these test"
- Removed: bad `config.yaml` start (FM-1), broken `policies.json` start (FM-2), body that never finishes (FM-5), audit outage while running (FM-9, FM-17). The code for them stays.
- The operator cases are one test with a loop, and the parallel test sends 100 requests instead of 500.
- The user limited the project to fewer than 50 tests in under one minute. v1 has 36 (about 7 s).
- The factory's review stage and the load test were skipped at the user's request, because of a deadline.

## v2 built outside the factory stages (2026-12-23)

- User: "Than impkeent only v1 and v2. USe only the mandatory tests" and "Avoid load test at this point". v3 (reload of connections) is dropped.
- v2 follows the approved requirements FR-4, FR-7, FR-9 and FR-13. `scripts/load.py` is left out, so NFR-1 and NFR-3 are not measured.
- `design.md`, `workplan.md` and `tests.md` describe v1 only. The v2 design is in the README, its tests in `tests/test_scorer.py`.
- 44 tests in about 6 s. No separate code review.

## Rejected requests are audited (2026-12-23)

- User: "You should store invalid request you rejects to auditing file too"
- `auditing.json` gets a line with `"decision": "rejected"` for each 422, 413 and 408, with the errors and up to 2,000 bytes
  of the body. This changes scenario 28 of design.md, which said that a rejected request leaves no audit line.
- The tests of rejected requests now check that no decision was recorded, and one new test checks the new lines.

## Strictest policy wins, and alerts.json (2026-12-23)

- User: "The worse score is taking, if one match policy says allow and other  match policy say alert, alert is taking. store alerts in the alerts.json file. If policy says alert, and another match policy says block. the request should be blocked"
- The strictest matching policy decides (`block`, then `alert`, then `allow`). This replaces "first match in insertion order"
  of the brief, FR-5 and design.md. Between equally strict policies, the oldest is reported in `matched_policy`.
- Every `alert` decision is also appended to `alerts.json` (setting `alerts_file`).

## Strictest policy wins: rolled back (2026-12-23)

- User: "My bad, roll it bacl"
- The first matching policy in insertion order decides again, as in the brief and FR-5. `alerts.json` stays.

## Claude as an optional scorer (2026-12-23)

- User: "Add the AI using my claudcode subscription. API key is in environment variable."
- New settings `scorer` (`simulated` by default, or `claude`) and `ai_model`. The key comes from `ANTHROPIC_API_KEY`.
- A missing key stops the start. A failed or refused call gives `unscored_action`, and the log now says why.
- Three new tests use a fake HTTP answer. The real API was not called: no key was available during the work.

## Policy name (2026-12-23)

- User: "Add policy name to the API and auditing files and everywhere else"
- New optional `name` on a policy. `matched_policy_name` is in the answers, `auditing.json`, `alerts.json` and the log line, and
  each policy in an audit line has its `name`. Without a name the value is `null`.
- Existing tests now check the name too; no new test was needed.

## use_ai_score (2026-12-23)

- User: "set scorer to claude and timeout to 3000 in config.yaml. Make the AI scorer as optional. Add to config file use_ai_score: true/false. ANd when false user random option."
- `use_ai_score: true` uses Claude, `false` uses random scores. `scorer` now only names the AI service, so `simulated` is gone.
- `config.yaml` has `use_ai_score: true`, `scorer: claude` and `ai_timeout_ms: 3000`. Without a `config.yaml` the scores are random.

## Request, response and exception logs (2026-12-23)

- User: "Add logs when necessary explicitly for exception and when a new request is received and before the response is sent. On request dump the full request in DEBUG mode, for response add to it the final decision. If its allow add it as INFO"
- `response_ready` replaces `connection_decided` and has the same fields. `allow` is INFO; `alert` and `block` are WARNING (our choice).
- New setting `log_level` (`info` by default, or `debug`). One new test.

## Random scores by default (2026-12-23)

- User: "set use_ai_score to false in config.yaml and push"
- The delivered `config.yaml` has `use_ai_score: false`, so the service starts without a key.

## First real Claude call (2026-12-23)

- The user ran the service with `use_ai_score: true` and their own key. A connection from `203.0.113.7` to `10.0.0.5`, port 3389,
  got the score 0.9 from Claude Haiku 5.5. The decision was `block`, because no policy matched.
- This was one call by hand. Response time, cost and the quality of the scores were not measured. The automated tests still use a
  fake answer.

## Policy names are not used twice (2026-12-23)

- User: "Block policy with the same name from creation"
- A new policy with a name that another policy has gets 409, and a `rejected` line in `auditing.json`. The comparison is exact,
  after spaces around the name are removed. Policies without a name are not limited, and a deleted name can be used again.
- A `policies.json` that already has the same name twice still loads. Two existing tests were extended.
