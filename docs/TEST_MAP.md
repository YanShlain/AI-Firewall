# Test map

Which tests prove each requirement and failure mode. Run one feature with `uv run pytest -m <feature>`.

## ai-firewall

| Requirement | Feature | Tests |
|---|---|---|
| FR-1 | policies | `test_example_create_brief_policy`, `test_edge_client_policy_id_is_ignored`, `test_edge_operators_and_spellings`, `test_edge_missing_or_empty_config_uses_defaults`, (slow test removed), `test_risk_fm3_policies_survive_a_restart_in_order`, `test_risk_fm7_invalid_policy_is_rejected`, `test_risk_fm14_failed_save_changes_nothing` |
| FR-2 | policies | `test_example_list_and_get_in_insertion_order`, `test_example_delete_policy`, `test_risk_fm3_policies_survive_a_restart_in_order`, `test_risk_fm12_many_requests_at_once`, `test_risk_fm13_parallel_changes_lose_nothing`, `test_risk_fm14_failed_save_changes_nothing`, `test_risk_fm15_unknown_policy_id_is_404` |
| FR-3 | connections | `test_example_brief_connection_is_blocked_and_readable`, `test_edge_no_match_is_blocked`, `test_risk_fm7_invalid_connection_is_rejected` |
| FR-4 | scoring | `test_example_score_is_reused_for_60_seconds`, `test_example_random_scores_are_mostly_low`, `test_risk_unscored_connection_gets_the_configured_action` (the timeout is not tested); Claude: `tests/test_claude_model.py` with a fake answer |
| FR-5 | engine | `test_example_first_matching_policy_decides`, `test_edge_policy_needs_all_conditions`, `test_edge_operators_and_spellings`, `test_risk_fm8_other_spelling_does_not_bypass_block` |
| FR-6 | engine | `test_edge_no_match_is_blocked` |
| FR-7 | scoring | `test_example_only_a_score_above_the_threshold_alerts`, `test_edge_high_score_never_weakens_a_block` |
| FR-8 | connections | `test_example_brief_connection_is_blocked_and_readable`, `test_risk_fm15_unknown_connection_id_is_404`, `test_risk_fm16_clean_stop_loses_no_decision` |
| FR-9 | scoring, connections | `test_risk_at_most_100_ai_calls_in_any_second`, `test_risk_fm12_many_requests_at_once` |
| FR-10 | audit | `test_example_one_connection_one_record_one_log_line`, `test_example_debug_shows_the_request_and_a_failure_is_logged`, (slow test removed) |
| FR-11 | delivery | `test_example_readme_has_run_steps_and_examples` |
| FR-12 | audit | `test_example_one_connection_one_record_one_log_line`, (slow test removed), `test_risk_fm10_audit_file_not_writable_at_startup`, `test_risk_fm10_cut_last_line_is_kept_apart`, `test_risk_fm11_failed_write_is_not_doubled`, `test_risk_fm12_many_requests_at_once`, `test_risk_fm16_clean_stop_loses_no_decision` |
| FR-13 | config | `test_example_settings_are_read_at_startup_only`, `test_edge_missing_or_empty_config_uses_defaults`, (slow test removed) |
| FM-1 | config | (slow test removed) |
| FM-2 | persistence | (slow test removed) |
| FM-3 | persistence | `test_risk_fm3_policies_survive_a_restart_in_order` |
| FM-4 | hostile | `test_risk_fm4_body_over_limit_is_413` |
| FM-5 | hostile | (slow test removed) |
| FM-6 | hostile | `test_risk_fm6_hostile_json_is_422` |
| FM-7 | hostile | `test_risk_fm7_invalid_policy_is_rejected`, `test_risk_fm7_invalid_connection_is_rejected` |
| FM-8 | engine | `test_risk_fm8_other_spelling_does_not_bypass_block` |
| FM-9 | audit | (slow test removed) |
| FM-10 | audit | `test_risk_fm10_audit_file_not_writable_at_startup`, `test_risk_fm10_cut_last_line_is_kept_apart` |
| FM-11 | audit | `test_risk_fm11_failed_write_is_not_doubled` |
| FM-12 | connections | `test_risk_fm12_many_requests_at_once` |
| FM-13 | policies | `test_risk_fm13_parallel_changes_lose_nothing` |
| FM-14 | policies | `test_risk_fm14_failed_save_changes_nothing` |
| FM-15 | policies, connections | `test_risk_fm15_unknown_policy_id_is_404`, `test_risk_fm15_unknown_connection_id_is_404` |
| FM-16 | persistence | `test_risk_fm16_clean_stop_loses_no_decision` |
| FM-17 | audit | (slow test removed) |
