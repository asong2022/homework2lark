from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize("name", ["README.md", "AI_INSTALL.md", "CONTRIBUTING.md"])
def test_current_instructions_do_not_require_the_removed_javascript_workspace(name: str) -> None:
    text = (ROOT / name).read_text(encoding="utf-8")
    commands = re.findall(r"(?m)^\s*((?:npm|npx|pnpm|yarn)\s+[^\n]+)", text)
    assert not commands, f"{name} still requires the removed browser runtime: {commands}"
