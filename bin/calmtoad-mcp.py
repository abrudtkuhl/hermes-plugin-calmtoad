#!/usr/bin/env python3
"""Find the installed Calm Toad desktop executable and run its stdio MCP server.

Hermes starts this launcher from mcp.json as `./bin/calmtoad-mcp.py`. The
launcher looks for the Calm Toad executable that the user installed, then
replaces itself with `<calmtoad> --mcp-stdio`, so stdin, stdout and stderr pass
straight through to Calm Toad's own MCP adapter.

It never downloads, installs, or updates anything, and it makes no network
requests. If Calm Toad cannot be found it prints a diagnostic to stderr and
exits 127; when stdin is piped it also answers the first JSON-RPC request with
an error that names the fix.

Search order:
  1. CALMTOAD_BIN, when set (absolute path to the executable). A bad value is an
     error, not a silent fallback.
  2. `calmtoad` on PATH (the Linux installer links ~/.local/bin/calmtoad).
  3. The default install locations for this operating system.

Values that look like an unexpanded `${VAR}` placeholder are treated as unset,
so the launcher still works when a client does not expand mcp.json env values.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

MCP_ARGS = ["--mcp-stdio"]
_PLACEHOLDER_RE = re.compile(r"^\$\{[^}]+\}$")


def _home(env: dict | None = None) -> Path:
    if env:
        home = env.get("HOME") or env.get("USERPROFILE")
        if home:
            return Path(home)
    return Path(os.path.expanduser("~"))


def _env_value(env: dict, key: str) -> str:
    """Return a usable env value, treating empty and unexpanded `${VAR}` placeholders as unset."""
    value = str(env.get(key, "") or "").strip()
    if not value or _PLACEHOLDER_RE.match(value):
        return ""
    return value


def _expand_home(value: str, env: dict) -> Path:
    if value == "~" or value.startswith("~/"):
        home = _home(env)
        suffix = value[2:] if value.startswith("~/") else ""
        return home / suffix if suffix else home
    return Path(value).expanduser()


def candidate_paths(platform: str, env: dict) -> list[Path]:
    """Default install locations, in priority order, for *platform* (sys.platform)."""
    home = _home(env)
    if platform == "darwin":
        return [
            Path("/Applications/Calm Toad.app/Contents/MacOS/calmtoad"),
            home / "Applications/Calm Toad.app/Contents/MacOS/calmtoad",
        ]
    if platform.startswith("linux") or platform.startswith("freebsd"):
        paths = [home / ".local/bin/calmtoad"]
        prefixes = []
        prefix_value = _env_value(env, "CALMTOAD_PREFIX")
        if prefix_value:
            prefix = _expand_home(prefix_value, env)
            if prefix.is_absolute():
                prefixes.append(prefix)
        prefixes.append(home / ".local/opt")
        for prefix in prefixes:
            paths.append(prefix / "calmtoad/Calm Toad/Calm Toad")
        paths.append(Path("/usr/local/bin/calmtoad"))
        return paths
    if platform in ("win32", "cygwin"):
        paths = []
        for var in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
            base = env.get(var)
            if base:
                paths.append(Path(base) / "Programs/Calm Toad/Calm Toad.exe")
                paths.append(Path(base) / "Calm Toad/Calm Toad.exe")
        paths.append(home / "Downloads/Calm Toad/Calm Toad.exe")
        return paths
    return []


def _is_executable(path: Path, platform: str) -> bool:
    try:
        if not path.is_file():
            return False
    except OSError:
        return False
    if platform in ("win32", "cygwin"):
        return True
    return os.access(path, os.X_OK)


def find_calmtoad(platform: str | None = None, env: dict | None = None) -> tuple[Path | None, list[str]]:
    """Return (executable, searched) where searched lists what was tried."""
    platform = platform or sys.platform
    env = dict(os.environ if env is None else env)
    searched: list[str] = []

    override = _env_value(env, "CALMTOAD_BIN")
    if override:
        path = _expand_home(override, env)
        searched.append(f"CALMTOAD_BIN={override}")
        if not path.is_absolute():
            return None, searched + ["CALMTOAD_BIN must be an absolute path"]
        if _is_executable(path, platform):
            return path, searched
        return None, searched + ["CALMTOAD_BIN is not an executable file"]

    prefix_value = _env_value(env, "CALMTOAD_PREFIX")
    if prefix_value and platform.startswith(("linux", "freebsd")):
        if not _expand_home(prefix_value, env).is_absolute():
            searched.append("CALMTOAD_PREFIX must be an absolute path")

    on_path = shutil.which("calmtoad", path=env.get("PATH"))
    searched.append("calmtoad on PATH")
    if on_path and _is_executable(Path(on_path), platform):
        return Path(on_path), searched

    for candidate in candidate_paths(platform, env):
        searched.append(str(candidate))
        if _is_executable(candidate, platform):
            return candidate, searched
    return None, searched


def not_found_message(searched: list[str]) -> str:
    return (
        "Calm Toad was not found on this computer. Install it from "
        "https://calmtoad.com (Mac and Linux: the install command on that page; "
        "Windows: Calm-Toad-Windows.zip), or set CALMTOAD_BIN to the absolute "
        "path of the Calm Toad executable and restart Hermes. Looked in: "
        + "; ".join(searched)
    )


def _report_not_found(searched: list[str]) -> int:
    message = not_found_message(searched)
    print(f"calmtoad-mcp launcher: {message}", file=sys.stderr, flush=True)
    # Answer the client's initialize request with a JSON-RPC error so the
    # failure is visible instead of a bare "server exited". Never block on a
    # terminal: only read piped stdin.
    request = None
    try:
        if not sys.stdin.isatty():
            line = sys.stdin.readline()
            request = json.loads(line) if line.strip() else None
    except (OSError, ValueError, AttributeError):
        request = None
    if isinstance(request, dict) and "id" in request:
        reply = {"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32000, "message": message}}
        print(json.dumps(reply), flush=True)
    return 127


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calmtoad-mcp",
        description="Run the Calm Toad desktop app's stdio MCP server.",
    )
    parser.add_argument(
        "--locate",
        action="store_true",
        help="Print the Calm Toad executable this launcher finds as JSON and exit.",
    )
    return parser


def main(argv: list[str]) -> int:
    args = _build_parser().parse_args(argv[1:])
    found, searched = find_calmtoad()
    if args.locate:
        print(json.dumps({"found": str(found) if found else None, "searched": searched}, indent=2))
        return 0 if found else 1
    if found is None:
        return _report_not_found(searched)
    command = [str(found), *MCP_ARGS]
    if os.name == "nt":
        import subprocess

        return subprocess.call(command)
    os.execv(str(found), command)
    return 1  # unreachable


if __name__ == "__main__":
    sys.exit(main(sys.argv))
