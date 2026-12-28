"""Launcher discovery and hand-off, using fake executables (no Calm Toad needed)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import LAUNCHER

sys.path.insert(0, str(LAUNCHER.parent))
import importlib.machinery
import importlib.util

loader = importlib.machinery.SourceFileLoader("calmtoad_mcp_launcher", str(LAUNCHER))
spec = importlib.util.spec_from_loader("calmtoad_mcp_launcher", loader)
launcher = importlib.util.module_from_spec(spec)
loader.exec_module(launcher)


def make_exe(path: Path, body: str = "#!/bin/sh\nexit 0\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    path.chmod(0o755)
    return path


def base_env(tmp_path: Path) -> dict:
    empty = tmp_path / "empty-bin"
    empty.mkdir(exist_ok=True)
    return {"HOME": str(tmp_path / "home"), "PATH": str(empty)}


def test_calmtoad_bin_override_wins(tmp_path):
    custom = make_exe(tmp_path / "custom" / "calmtoad")
    on_path = make_exe(tmp_path / "path" / "calmtoad")
    env = base_env(tmp_path) | {"CALMTOAD_BIN": str(custom), "PATH": str(on_path.parent)}
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == custom


def test_bad_override_is_an_error_not_a_fallback(tmp_path):
    on_path = make_exe(tmp_path / "path" / "calmtoad")
    env = base_env(tmp_path) | {"CALMTOAD_BIN": str(tmp_path / "missing"), "PATH": str(on_path.parent)}
    found, searched = launcher.find_calmtoad("linux", env)
    assert found is None
    assert "CALMTOAD_BIN is not an executable file" in searched


def test_relative_override_rejected(tmp_path):
    env = base_env(tmp_path) | {"CALMTOAD_BIN": "calmtoad"}
    found, searched = launcher.find_calmtoad("linux", env)
    assert found is None
    assert "CALMTOAD_BIN must be an absolute path" in searched


def test_path_lookup(tmp_path):
    on_path = make_exe(tmp_path / "path" / "calmtoad")
    env = base_env(tmp_path) | {"PATH": str(on_path.parent)}
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == on_path


def test_linux_default_install_location(tmp_path):
    env = base_env(tmp_path)
    installed = make_exe(Path(env["HOME"]) / ".local/opt/calmtoad/Calm Toad/Calm Toad")
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == installed


def test_linux_custom_prefix(tmp_path):
    env = base_env(tmp_path) | {"CALMTOAD_PREFIX": str(tmp_path / "apps")}
    installed = make_exe(tmp_path / "apps/calmtoad/Calm Toad/Calm Toad")
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == installed


def test_macos_user_applications(tmp_path):
    env = base_env(tmp_path)
    installed = make_exe(Path(env["HOME"]) / "Applications/Calm Toad.app/Contents/MacOS/calmtoad")
    candidates = launcher.candidate_paths("darwin", env)
    assert candidates[0] == Path("/Applications/Calm Toad.app/Contents/MacOS/calmtoad")
    assert installed in candidates


def test_not_executable_is_skipped(tmp_path):
    env = base_env(tmp_path)
    target = Path(env["HOME"]) / ".local/bin/calmtoad"
    target.parent.mkdir(parents=True)
    target.write_text("not executable")
    target.chmod(0o644)
    found, searched = launcher.find_calmtoad("linux", env)
    assert found is None
    assert str(target) in searched


def run_launcher(env_extra: dict, stdin: str = "") -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CALMTOAD_")}
    env.update(env_extra)
    return subprocess.run([sys.executable, str(LAUNCHER)], input=stdin, capture_output=True,
                          text=True, env=env, timeout=30)


def test_hands_off_to_calmtoad_with_mcp_flag(tmp_path):
    fake = make_exe(tmp_path / "fake-calmtoad", '#!/bin/sh\necho "args:$*"\ncat\n')
    result = run_launcher({"CALMTOAD_BIN": str(fake)}, stdin='{"ping":1}\n')
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["args:--mcp-stdio", '{"ping":1}']


def test_missing_calmtoad_returns_jsonrpc_error(tmp_path):
    env = base_env(tmp_path)
    result = run_launcher(env | {"HOME": env["HOME"]}, stdin=json.dumps(
        {"jsonrpc": "2.0", "id": 7, "method": "initialize", "params": {}}) + "\n")
    if result.returncode == 0:
        pytest.skip("Calm Toad is installed on this machine")
    assert result.returncode == 127
    reply = json.loads(result.stdout.strip().splitlines()[-1])
    assert reply["id"] == 7
    assert "Calm Toad was not found" in reply["error"]["message"]
    assert "CALMTOAD_BIN" in result.stderr


def test_locate_flag_reports_json(tmp_path):
    fake = make_exe(tmp_path / "fake-calmtoad")
    env = dict(os.environ, CALMTOAD_BIN=str(fake))
    result = subprocess.run([sys.executable, str(LAUNCHER), "--locate"], capture_output=True,
                            text=True, env=env, timeout=30)
    assert result.returncode == 0
    assert json.loads(result.stdout)["found"] == str(fake)
