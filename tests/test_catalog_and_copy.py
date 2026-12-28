"""Publishing metadata, copy rules, and Hermes admission validation."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import PLUGIN_ROOT

TEXT_SUFFIXES = {".md", ".json", ".yaml", ".toml", ".py", ""}


def plugin_files():
    for path in PLUGIN_ROOT.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and ".pytest_cache" not in path.parts:
            yield path


def test_no_em_or_en_dashes_in_plugin_copy():
    offenders = []
    for path in plugin_files():
        if path.suffix in TEXT_SUFFIXES or path.name == "calmtoad-mcp":
            text = path.read_text(encoding="utf-8")
            if "\u2014" in text or "\u2013" in text:
                offenders.append(str(path.relative_to(PLUGIN_ROOT)))
    assert offenders == []


def test_no_compiled_or_bytecode_payloads():
    for path in plugin_files():
        head = path.read_bytes()[:4]
        assert not head.startswith((b"\x7fELF", b"MZ", b"\x00asm", b"\xcf\xfa\xed\xfe")), path
        assert path.suffix not in {".pyc", ".pyo", ".so", ".dylib", ".dll", ".wasm"}, path


def test_catalog_draft_is_not_shipped_in_the_plugin():
    assert not (PLUGIN_ROOT / "catalog-entry-draft.yaml").exists()


def test_manifest_points_at_the_public_repository():
    import json
    manifest = json.loads((PLUGIN_ROOT / "plugin.json").read_text())
    assert manifest["repository"] == "https://github.com/abrudtkuhl/hermes-plugin-calmtoad"
    readme = (PLUGIN_ROOT / "README.md").read_text()
    assert "https://github.com/abrudtkuhl/hermes-plugin-calmtoad" in readme
    assert "<REPO_URL>" not in readme and "<COMMIT_SHA>" not in readme


def test_hermes_cli_validate_passes():
    hermes = shutil.which("hermes", path=str(Path(os.sys.executable).parent)) or shutil.which("hermes")
    if not hermes:
        pytest.skip("hermes CLI not on PATH")
    env = dict(os.environ)
    result = subprocess.run([hermes, "plugins", "validate", str(PLUGIN_ROOT)],
                            capture_output=True, text=True, env=env, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Validation passed" in result.stdout
    assert "security scan" in result.stdout and "safe" in result.stdout
