"""Every file that names the version must agree with ai_delegate.__version__."""
import re
from pathlib import Path

import pytest

from ai_delegate import __version__

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("path,pattern", [
    ("pyproject.toml", r'^version = "(.+)"'),
    (".claude-plugin/plugin.json", r'"version": "(.+)"'),
    (".claude-plugin/marketplace.json", r'"version": "(.+)"'),
    ("skills/ai-delegate/SKILL.md", r'version: "(.+)"'),
    ("README.md", r"badge/version-(.+)-blue"),
])
def test_version_matches(path, pattern):
    assert re.findall(pattern, (ROOT / path).read_text(), re.M) == [__version__]
