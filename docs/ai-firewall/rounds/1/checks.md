GATE: PASS
ROUND: 1
SOURCE_SHA: 0c384d82a78415d670dec2576b87025241826250291d006e6f0cdabf3afefbb6
TESTS_SHA: ebc777d6bb707a728667be4d84a825d06df7ba7cd146936af0281a59e56b9b18

- [x] test baseline
- [x] forbidden patterns
- [x] firewall: uv sync
- [x] firewall: ruff
- [x] firewall: mypy --strict
- [x] firewall: pytest - 54 passed, 1 warning in 14.96s (17 s)
- [x] firewall: smoke boot
- [x] firewall: contract fuzz (9 s)

## Slowest tests
```
3.50s setup    tests/test_config.py::test_risk_fm1_bad_config_stops_the_start[policies_file: [-config.yaml]
2.45s setup    tests/test_audit.py::test_risk_fm9_failing_audit_forces_block
1.99s setup    tests/test_persistence.py::test_risk_fm2_broken_policies_file_stops_the_start[empty]
1.75s call     tests/test_connections_api.py::test_risk_fm12_many_requests_at_once
1.01s call     tests/test_connections_api.py::test_risk_fm5_body_that_never_finishes
```
