STATUS: READY

# Acceptance tests: ai-firewall v1

All tests go through the HTTP API, the files in `DATA_DIR`, `config.yaml`, stdout, or a real server process.
The exceptions are names and hooks that design.md publishes for tests: `create_app`, `Settings`, `load_settings`,
`ConfigError`, and replacing `os.fsync` / `os.replace` (FM-11, FM-14).

Failure mode tests are named `test_risk_fm<N>_...`. The workplan says `test_fm<N>_...`, but the factory requires the prefix
`test_risk_`. To run one: `uv run pytest -k fm9_`.

| Scenario | Tests |
|---|---|
| 1 | `test_example_create_brief_policy` |
| 2, 6 | `test_example_brief_connection_is_blocked_and_readable` |
| 3 | `test_example_list_and_get_in_insertion_order` |
| 4, 5 | `test_example_first_matching_policy_decides` |
| 7 | `test_example_one_connection_one_record_one_log_line` |
| 8 | `test_risk_fm3_policies_survive_a_restart_in_order` |
| 9 | `test_example_healthz` |
| 10 | `test_risk_fm7_invalid_connection_is_rejected` |
| 11 | `test_risk_fm4_body_over_limit_is_413` |
| 12, 18 | `test_edge_no_match_is_blocked` |
| 13 | `test_risk_fm7_invalid_policy_is_rejected`, `test_edge_operators_and_spellings` |
| 14, 15 | `test_edge_missing_or_empty_config_uses_defaults` |
| 16 | `test_edge_client_policy_id_is_ignored` |
| 17 | `test_edge_policy_needs_all_conditions` |
| 19, 20, 21 | `test_edge_operators_and_spellings` |
| 22 | `test_risk_fm8_other_spelling_does_not_bypass_block` |
| 25 | `test_example_settings_are_read_at_startup_only` |
| 26 | `test_risk_fm16_clean_stop_loses_no_decision` |
| 28 | `test_risk_fm4_body_over_limit_is_413`, `test_risk_fm6_hostile_json_is_422`, both `test_risk_fm7_...` tests, `test_risk_fm14_failed_save_changes_nothing` |
| 29 | `test_risk_fm13_parallel_changes_lose_nothing` |
| 30 | `test_risk_fm12_many_requests_at_once` |

| Failure mode | Tests |
|---|---|
| FM-1 | not automated: slow test removed at the user's request |
| FM-2 | not automated: slow test removed at the user's request |
| FM-3 | `test_risk_fm3_policies_survive_a_restart_in_order` |
| FM-4 | `test_risk_fm4_body_over_limit_is_413` |
| FM-5 | not automated: slow test removed at the user's request |
| FM-6 | `test_risk_fm6_hostile_json_is_422` |
| FM-7 | `test_risk_fm7_invalid_policy_is_rejected`, `test_risk_fm7_invalid_connection_is_rejected` |
| FM-8 | `test_risk_fm8_other_spelling_does_not_bypass_block` |
| FM-9 | not automated: slow test removed at the user's request |
| FM-10 | `test_risk_fm10_audit_file_not_writable_at_startup`, `test_risk_fm10_cut_last_line_is_kept_apart` |
| FM-11 | `test_risk_fm11_failed_write_is_not_doubled` |
| FM-12 | `test_risk_fm12_many_requests_at_once` |
| FM-13 | `test_risk_fm13_parallel_changes_lose_nothing` |
| FM-14 | `test_risk_fm14_failed_save_changes_nothing` |
| FM-15 | `test_risk_fm15_unknown_policy_id_is_404`, `test_risk_fm15_unknown_connection_id_is_404` |
| FM-16 | `test_risk_fm16_clean_stop_loses_no_decision` |
| FM-17 | not automated: slow test removed at the user's request |

Also covered: `test_perf_evaluation_reads_no_file` (NFR-9),
`test_example_readme_has_run_steps_and_examples` (FR-11).

## Not tested

- Speed (NFR-1, NFR-3): design.md says no performance test in v1. `scripts/load.py` measures it in v2. The factory
  still requires a `test_perf_*` name, so the NFR-9 test (no file read per connection) has it. It measures no time.
- FR-4, FR-7 and FR-9 beyond their v1 behavior, NFR-2, and the reload of connections: v2 and v3.
- `uv run main.py` with a good config: port 8000 is fixed and may be in use. The builder checks it by hand.
- The README examples are checked for presence, not run. The builder runs each one once.
- By the user's choice only the mandatory tests are kept: one core behavior per requirement and the failure modes. Not covered
  by a test: scenarios 23, 24 and 27, ports 1 and 65535 and a body of exactly 65,536 bytes accepted, timestamp offsets, wrong
  content types, the error body not repeating the input, a config with values outside FM-1's list, and policies.json
  with a BOM, in UTF-16, with a duplicate id, or replaced by a folder.
