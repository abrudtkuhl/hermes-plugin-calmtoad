"""Launcher discovery and hand-off, using fake executables (no Calm Toad needed)."""

import io
import json
import os
import subprocess
import sys
from pathlib import Path

from conftest import LAUNCHER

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


def test_placeholder_override_is_treated_as_unset(tmp_path):
    on_path = make_exe(tmp_path / "path" / "calmtoad")
    env = base_env(tmp_path) | {"CALMTOAD_BIN": "${CALMTOAD_BIN}", "PATH": str(on_path.parent)}
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == on_path


def test_placeholder_prefix_is_treated_as_unset(tmp_path):
    env = base_env(tmp_path) | {"CALMTOAD_PREFIX": "${CALMTOAD_PREFIX}"}
    installed = make_exe(Path(env["HOME"]) / ".local/bin/calmtoad")
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == installed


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


def test_linux_custom_prefix_expands_tilde(tmp_path):
    env = base_env(tmp_path)
    home = Path(env["HOME"])
    installed = make_exe(home / "apps/calmtoad/Calm Toad/Calm Toad")
    env["CALMTOAD_PREFIX"] = "~/apps"
    found, _ = launcher.find_calmtoad("linux", env)
    assert found == installed


def test_linux_relative_prefix_is_rejected(tmp_path):
    env = base_env(tmp_path) | {"CALMTOAD_PREFIX": "relative/apps"}
    found, searched = launcher.find_calmtoad("linux", env)
    assert found is None
    assert "CALMTOAD_PREFIX must be an absolute path" in searched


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


def _launcher_command() -> list[str]:
    if os.name == "nt":
        return [sys.executable, str(LAUNCHER)]
    return [str(LAUNCHER)]


def _clean_env(tmp_path: Path, extra: dict) -> dict:
    """A small fixed environment: no inherited CALMTOAD_* or real PATH entries."""
    env = {
        "HOME": str(tmp_path / "home"),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
    }
    env.update(extra)
    return env


def run_launcher(tmp_path: Path, env_extra: dict, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        _launcher_command(), input=stdin, capture_output=True, text=True,
        env=_clean_env(tmp_path, env_extra), timeout=30,
    )


def test_hands_off_to_calmtoad_with_mcp_flag(tmp_path):
    fake = make_exe(tmp_path / "fake-calmtoad", '#!/bin/sh\necho "args:$*"\ncat\n')
    result = run_launcher(tmp_path, {"CALMTOAD_BIN": str(fake)}, stdin='{"ping":1}\n')
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["args:--mcp-stdio", '{"ping":1}']


def test_missing_calmtoad_returns_jsonrpc_error(tmp_path):
    missing = tmp_path / "no-such-calmtoad"
    result = run_launcher(
        tmp_path, {"CALMTOAD_BIN": str(missing)},
        stdin=json.dumps({"jsonrpc": "2.0", "id": 7, "method": "initialize", "params": {}}) + "\n",
    )
    assert result.returncode == 127, result.stderr
    reply = json.loads(result.stdout.strip().splitlines()[-1])
    assert reply["id"] == 7
    assert "Calm Toad was not found" in reply["error"]["message"]
    assert "CALMTOAD_BIN" in result.stderr


def test_report_not_found_does_not_block_on_a_terminal(monkeypatch):
    class TtyStdin:
        def isatty(self):
            return True

        def readline(self):
            raise AssertionError("must not read from a terminal")

    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr(launcher.sys, "stdin", TtyStdin())
    monkeypatch.setattr(launcher.sys, "stdout", out)
    monkeypatch.setattr(launcher.sys, "stderr", err)
    assert launcher._report_not_found(["CALMTOAD_BIN=/missing"]) == 127
    assert out.getvalue() == ""
    assert "Calm Toad was not found" in err.getvalue()


def test_locate_flag_reports_json(tmp_path):
    fake = make_exe(tmp_path / "fake-calmtoad")
    located = subprocess.run(
        [*_launcher_command(), "--locate"], capture_output=True, text=True,
        env=_clean_env(tmp_path, {"CALMTOAD_BIN": str(fake)}), timeout=30,
    )
    assert located.returncode == 0, located.stderr
    assert json.loads(located.stdout)["found"] == str(fake)


def test_locate_rejects_unknown_arguments_instead_of_starting_the_server(tmp_path):
    fake = make_exe(tmp_path / "fake-calmtoad", '#!/bin/sh\necho "started"\n')
    result = subprocess.run(
        [*_launcher_command(), "--locate", "--verbose"], input="", capture_output=True, text=True,
        env=_clean_env(tmp_path, {"CALMTOAD_BIN": str(fake)}), timeout=30,
    )
    assert result.returncode == 2, result.stdout + result.stderr
    assert "started" not in result.stdout
    assert "usage" in result.stderr.lower()
