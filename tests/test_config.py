"""Settings from config.yaml: defaults, paths, bad files, no reload while running."""

from pathlib import Path

import pytest
from conftest import (
    MATCH_ALL,
    create_policy,
    list_policies,
    post_connection,
    running_app,
    wait_for_audit,
)

from app.config import load_settings

pytestmark = pytest.mark.config

DEFAULTS = {
    "policies_file": "policies.json",
    "audit_file": "auditing.json",
    "alerts_file": "alerts.json",
    "log_level": "info",
    "use_ai_score": False,
    "scorer": "claude",
    "ai_model": "claude-haiku-5-5",
    "ai_calls_per_second": 100,
    "ai_timeout_ms": 100,
    "score_reuse_seconds": 60,
    "alert_threshold": 0.8,
    "unscored_action": "block",
}


def write_config(folder: Path, text: str) -> Path:
    path = folder / "config.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_example_settings_are_read_at_startup_only(tmp_path: Path) -> None:
    """FR-13: a changed setting is used after a restart, and not before."""
    data = tmp_path / "data"
    # Given a running service whose config.yaml names its files (one relative, one absolute path)
    other = tmp_path / "other.json"
    write_config(tmp_path, f"policies_file: rules.json\naudit_file: '{other.as_posix()}'\n")
    with running_app(data, config_dir=tmp_path) as client:
        policy = create_policy(client, "allow", MATCH_ALL)
        assert (data / "rules.json").exists()
        # When the file is changed while it runs
        write_config(tmp_path, "policies_file: new.json\naudit_file: new-audit.json\n")
        # Then the old settings stay in use
        post_connection(client)
        wait_for_audit(tmp_path, 1, "other.json")
        assert list_policies(client) == [policy]
        assert not (data / "new-audit.json").exists()
    # And the new ones are used after a restart
    with running_app(data, config_dir=tmp_path) as client:
        assert list_policies(client) == []
        post_connection(client)
        wait_for_audit(data, 1, "new-audit.json")


@pytest.mark.parametrize("text", [None, ""], ids=["missing", "empty"])
def test_edge_missing_or_empty_config_uses_defaults(tmp_path: Path, text: str | None) -> None:
    """FR-13, FR-1: no config.yaml, or an empty one, means the documented defaults."""
    if text is not None:
        write_config(tmp_path, text)
    assert load_settings(tmp_path / "config.yaml").model_dump() == DEFAULTS
    with running_app(tmp_path / "data", config_dir=tmp_path) as client:
        create_policy(client, "allow", MATCH_ALL)
        post_connection(client)
        wait_for_audit(tmp_path / "data", 1)
    assert (tmp_path / "data" / "policies.json").exists()
