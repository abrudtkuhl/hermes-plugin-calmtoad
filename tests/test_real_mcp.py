"""Integration tests against the real Calm Toad MCP server, started through the launcher."""

import json
import os
import re
import subprocess
import sys

import pytest

from conftest import LAUNCHER

EXPECTED_TOOLS = {
    "start_crawl", "get_crawl_status", "list_runs", "cancel_crawl", "get_crawl_summary",
    "list_findings", "get_finding_evidence", "get_audit_report", "list_pages", "list_links",
    "compare_runs", "export_crawl", "next_actions", "check_bot_access", "export_agent_brief",
    "get_export_status", "get_seo_skill",
}


class McpProcess:
    def __init__(self, calmtoad_bin: str, data_dir):
        env = dict(os.environ)
        env["CALMTOAD_BIN"] = calmtoad_bin
        env["CALMTOAD_DATA_DIR"] = str(data_dir)
        self.proc = subprocess.Popen(
            [sys.executable, str(LAUNCHER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=env,
        )
        self.next_id = 0

    def request(self, method, params=None):
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            message["params"] = params
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise AssertionError(f"server closed stdout: {self.proc.stderr.read()}")
            reply = json.loads(line)
            if reply.get("id") == self.next_id:
                return reply

    def notify(self, method):
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def initialize(self):
        reply = self.request("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "calmtoad-plugin-tests", "version": "0"},
        })
        self.notify("notifications/initialized")
        return reply

    def call(self, name, arguments=None):
        return self.request("tools/call", {"name": name, "arguments": arguments or {}})

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


@pytest.fixture
def server(calmtoad_bin, tmp_path):
    mcp = McpProcess(calmtoad_bin, tmp_path / "calmtoad-data")
    try:
        yield mcp
    finally:
        mcp.close()


def test_initialize_through_launcher(server):
    reply = server.initialize()
    result = reply["result"]
    assert result["serverInfo"]["name"] == "calmtoad-desktop-mcp"
    assert "tools" in result["capabilities"]


def test_lists_all_calmtoad_tools(server):
    server.initialize()
    tools = server.request("tools/list")["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert names == EXPECTED_TOOLS, names ^ EXPECTED_TOOLS
    by_name = {tool["name"]: tool for tool in tools}
    assert by_name["start_crawl"]["annotations"]["readOnlyHint"] is False
    assert by_name["get_crawl_summary"]["annotations"]["readOnlyHint"] is True
    assert set(by_name["start_crawl"]["inputSchema"]["required"]) == {"seed_url", "request_key"}


def test_results_need_the_open_app_or_report_state(server):
    """With an isolated data dir the desktop app is not paired, so result tools
    must fail with a clear setup error instead of returning an empty clean audit."""
    server.initialize()
    reply = server.call("list_runs")
    result = reply["result"]
    assert result.get("isError") is True
    structured = result.get("structuredContent") or {}
    code = (structured.get("error") or {}).get("code")
    text = json.dumps(result)
    assert code in {"mcp_disabled", "app_not_running"} or "mcp_disabled" in text or "app_not_running" in text


def test_seo_skill_guides_are_available_without_the_app(server):
    server.initialize()
    reply = server.call("get_seo_skill")
    result = reply["result"]
    assert not result.get("isError")
    names = {s["name"] for s in result["structuredContent"]["data"]["skills"]}
    assert "technical-seo-audit" in names


def _schema_property_names(schema) -> set[str]:
    names: set[str] = set()
    if isinstance(schema, dict):
        props = schema.get("properties")
        if isinstance(props, dict):
            for key, value in props.items():
                names.add(key)
                names |= _schema_property_names(value)
        for key in ("items", "additionalProperties"):
            if isinstance(schema.get(key), dict):
                names |= _schema_property_names(schema[key])
    elif isinstance(schema, list):
        for item in schema:
            names |= _schema_property_names(item)
    return names


def test_skill_docs_only_name_real_tools(server):
    from conftest import PLUGIN_ROOT

    server.initialize()
    tools = server.request("tools/list")["result"]["tools"]
    names = {tool["name"] for tool in tools}
    argument_names: set[str] = set()
    for tool in tools:
        argument_names |= _schema_property_names(tool.get("inputSchema"))
    docs = list((PLUGIN_ROOT / "skills").rglob("*.md"))
    assert docs
    mentioned: set[str] = set()
    for doc in docs:
        for token in re.findall(r"`([A-Za-z0-9_:.-]+)`", doc.read_text()):
            token = token.removeprefix("mcp__calmtoad__")
            if re.fullmatch(r"[a-z]+(?:_[a-z]+)+", token):
                mentioned.add(token)
    assert names <= mentioned, names - mentioned
    tool_like = {m for m in mentioned if m.split("_")[0] in {
        "start", "get", "list", "cancel", "compare", "export", "next", "check"}} - argument_names
    assert tool_like <= names, tool_like - names
