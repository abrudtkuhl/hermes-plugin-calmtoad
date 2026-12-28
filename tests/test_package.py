"""The package loads through Hermes's own portable Agent Plugins v1 reader."""

import json
import os
import stat
from pathlib import Path

import pytest

from conftest import LAUNCHER, PLUGIN_ROOT

agent_plugins = pytest.importorskip("hermes_cli.agent_plugins")


@pytest.fixture
def package(tmp_path):
    return agent_plugins.load_agent_plugin(PLUGIN_ROOT, tmp_path / "data")


def test_manifest_loads_without_diagnostics(package):
    assert package.manifest["name"] == "calmtoad"
    assert package.manifest["version"] == "0.1.0"
    problems = [d for d in package.diagnostics if "unknown" not in str(getattr(d, "message", d))]
    assert problems == [], problems


def test_mcp_server_resolves_to_bundled_launcher(package):
    server = package.mcp_servers["calmtoad"]
    assert Path(server["command"]).resolve() == LAUNCHER.resolve()
    assert server["args"] == []
    assert server["env"]["PLUGIN_ROOT"] == str(PLUGIN_ROOT.resolve())


def test_launcher_is_executable_source():
    mode = LAUNCHER.stat().st_mode
    assert mode & stat.S_IXUSR
    head = LAUNCHER.read_bytes()[:64]
    assert head.startswith(b"#!/usr/bin/env python3")
    # Catalog rule 17: no compiled payloads.
    assert not head.startswith((b"\x7fELF", b"MZ", b"\x00asm"))


def _spawn_env(package):
    """Environment the MCP stdio child gets, built the way Hermes builds it at spawn."""
    transport = pytest.importorskip("tools.mcp.transport")
    server = dict(package.mcp_servers["calmtoad"])
    rendered = transport._interpolate_env_vars(server)
    return transport._build_safe_env(rendered.get("env"))


OPTIONAL = ("CALMTOAD_BIN", "CALMTOAD_DATA_DIR", "CALMTOAD_PREFIX")


def test_optional_env_not_forwarded_when_unset(tmp_path, monkeypatch):
    for name in OPTIONAL:
        monkeypatch.delenv(name, raising=False)
    package = agent_plugins.load_agent_plugin(PLUGIN_ROOT, tmp_path / "data")
    env = _spawn_env(package)
    # An unset optional variable must not reach the launcher as the literal placeholder,
    # which the launcher would treat as a bad CALMTOAD_BIN override.
    for name in OPTIONAL:
        assert name not in env, (name, env.get(name))


def test_optional_env_forwarded_when_set(tmp_path, monkeypatch):
    monkeypatch.setenv("CALMTOAD_BIN", "/opt/custom/calmtoad")
    package = agent_plugins.load_agent_plugin(PLUGIN_ROOT, tmp_path / "data")
    env = _spawn_env(package)
    assert env["CALMTOAD_BIN"] == "/opt/custom/calmtoad"


def test_skills_are_discovered(package):
    names = sorted(skill.name for skill in package.skills)
    assert names == ["calmtoad-accessibility-audit", "calmtoad-technical-seo-audit"]
    for skill in package.skills:
        assert skill.description


def test_mcp_json_declares_no_credentials():
    config = json.loads((PLUGIN_ROOT / "mcp.json").read_text())
    env = config["mcpServers"]["calmtoad"]["env"]
    for key, value in env.items():
        assert value == "${" + key + "}", (key, value)
