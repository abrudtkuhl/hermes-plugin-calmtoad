# Setup and troubleshooting

## Requirements

- Calm Toad desktop app 0.30.0 or newer, installed on the same computer as
  Hermes. Download: https://calmtoad.com
- Python 3.9 or newer to run the plugin's small launcher script
  (`bin/calmtoad-mcp.py`). Hermes ships its own Python, but the launcher uses
  `python3` from PATH.
- macOS or Linux. On Windows, see "Windows" below.

## Turn on AI access

1. Open Calm Toad.
2. Choose **Tools > AI Connections** and turn on **Enable AI access**.

The MCP server answers `get_seo_skill` even when the app is closed, but
crawls and results need the app open with AI access on.

## Custom install location

If Calm Toad is installed somewhere the launcher does not check, set
`CALMTOAD_BIN` to the absolute path of the executable in the environment
Hermes runs in (or in the Hermes profile `.env`), then restart Hermes.
`CALMTOAD_PREFIX` accepts `~` and must be an absolute path. Values that are
still an unexpanded `${VAR}` placeholder are ignored.

Note that Calm Toad checks GitHub Releases for app updates when update checks
are enabled (on by default), and `start_crawl` with `check_external_links: true`
sends requests to external link hosts.

Check what the launcher finds:

```bash
./bin/calmtoad-mcp.py --locate
```

Default locations checked:

- macOS: `/Applications/Calm Toad.app/Contents/MacOS/calmtoad`, then
  `~/Applications/Calm Toad.app/Contents/MacOS/calmtoad`
- Linux: `calmtoad` on PATH, `~/.local/bin/calmtoad`,
  `$CALMTOAD_PREFIX/calmtoad/Calm Toad/Calm Toad` or
  `~/.local/opt/calmtoad/Calm Toad/Calm Toad`, `/usr/local/bin/calmtoad`

## Windows

Windows cannot run the Python launcher directly. Add a same-name server to
your Hermes `config.yaml` that points at the executable from
`Calm-Toad-Windows.zip`. A `config.yaml` server replaces the plugin's command:

```yaml
mcp_servers:
  calmtoad:
    command: 'C:\path\to\Calm Toad\Calm Toad.exe'
    args: ["--mcp-stdio"]
```

## Common errors

- `mcp_disabled`: open Calm Toad, choose Tools > AI Connections, and turn on
  Enable AI access.
- `app_not_running`: open Calm Toad.
- Server fails to start and the log says "Calm Toad was not found": install
  Calm Toad or set `CALMTOAD_BIN`.
