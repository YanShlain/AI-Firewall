"""The README that is delivered with the service."""

import re

import pytest
from conftest import ROOT

pytestmark = pytest.mark.delivery


def test_example_readme_has_run_steps_and_examples() -> None:
    """FR-11: how to run comes first, then curl examples for bash and for Windows PowerShell."""
    # Given the README
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    # When a new user reads it, then the start command comes before the first example
    assert 0 <= text.find("uv run main.py") < text.find("curl")
    # And the asked topics are there
    for topic in ("design", "anomaly", "limitation"):
        assert topic in text.lower(), topic
    # And each shell has an example for every endpoint
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", text, re.M | re.S)
    for command in (r"\bcurl(?!\.exe)\b", r"\bcurl\.exe\b"):
        examples = "\n".join(block for block in blocks if re.search(command, block))
        for part in ("/healthz", "/policies", "/policies/", "/connections", "/connections/"):
            assert part in examples, (command, part)
        assert "DELETE" in examples, command
