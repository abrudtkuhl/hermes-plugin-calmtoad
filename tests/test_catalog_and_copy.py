"""Publishing metadata, copy rules, and Hermes admission validation."""

import os
import subprocess
import sys
from pathlib import Path

from conftest import HERMES_REPO, LAUNCHER, PLUGIN_ROOT

TEXT_SUFFIXES = {".md", ".json", ".yaml", ".toml", ".py", ""}


def plugin_files():
    for path in PLUGIN_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(PLUGIN_ROOT)
        if any(part.startswith(".") for part in rel.parts) or "__pycache__" in rel.parts:
            continue
        yield path


def test_no_em_or_en_dashes_in_plugin_copy():
    offenders = []
    for path in plugin_files():
        if path.suffix in TEXT_SUFFIXES or path.name == "calmtoad-mcp.py":
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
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


def test_launcher_is_scanned_as_code_by_hermes():
    """The launcher is the package's only executable code; Hermes must treat it as code."""
    from hermes_cli.plugins_install_scan import CODE_FILE_EXTENSIONS

    assert LAUNCHER.suffix.lower() in CODE_FILE_EXTENSIONS


def _hermes_env() -> dict:
    env = dict(os.environ)
    if HERMES_REPO:
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = HERMES_REPO + (os.pathsep + existing if existing else "")
    return env


def test_hermes_cli_validate_passes():
    result = subprocess.run(
        [sys.executable, "-m", "hermes_cli.main", "plugins", "validate", str(PLUGIN_ROOT)],
        capture_output=True, text=True, env=_hermes_env(), timeout=120,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Validation passed" in result.stdout, output
    assert "security scan" in result.stdout and "safe" in result.stdout, output
