import os
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = PLUGIN_ROOT / "bin" / "calmtoad-mcp"

HERMES_REPO = os.environ.get("HERMES_AGENT_REPO")
if HERMES_REPO and HERMES_REPO not in sys.path:
    sys.path.insert(0, HERMES_REPO)


def real_calmtoad() -> str | None:
    """A Calm Toad executable with --mcp-stdio, from CALMTOAD_TEST_BIN or the downloaded release."""
    candidates = [os.environ.get("CALMTOAD_TEST_BIN")]
    candidates.append("/workspace/hermes-work/calmtoad-release/Calm Toad/Calm Toad")
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


@pytest.fixture
def calmtoad_bin() -> str:
    found = real_calmtoad()
    if not found:
        pytest.skip("no Calm Toad executable (set CALMTOAD_TEST_BIN)")
    return found
