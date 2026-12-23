Reply to round 2, question 3 (what if the client sends a policy_id), verbatim, sent while intake round 3 was running:

Question 3, no client IDs

Reply to round 2, question 4 (what can the YAML file change), verbatim:

Question 4: YAML setting that defaults to block

Final reply, verbatim, to the remaining questions and the targets table:

Defaults

(Orchestrator note, not the user's words. The list the user accepted with "Defaults", using the question numbers in requirements.md:
- 5A: v1 decides by policies only, `anomaly_score: null`, no "unscored" block; the random score arrives in v2.
- 3B: a `policy_id` sent by the client is ignored and a GUID is always generated.
- 1A, as worded to the user: from v2, a connection with no score gets the YAML setting (`block` by default), whatever the matched policy says.
- 2A: score reuse for 60 seconds, set in the YAML file.
- 6A: the pull request to `master` is opened for the user, who merges it; work continues on `dev`.
- 7A: every policy in each audit record, marked matched or not, plus the one that decided.
- 8A: block and log an error when `auditing.json` cannot be written.
- The whole targets table, rows 1-21.
Question 4 is option B, answered above in the user's own words. The user was told that `docs/ai-firewall/` will be committed to the public repository unless they object, and did not object.)
