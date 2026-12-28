# Calm Toad for Hermes Agent

Run local technical SEO and accessibility audits from [Hermes Agent](https://github.com/NousResearch/hermes-agent) with [Calm Toad](https://calmtoad.com), the free desktop SEO crawler.

This is a portable [Agent Plugins v1](https://agent-plugins.org) package, the same format Hermes uses for its Snyk, Patsnap and Blender MCP plugins. It has no `plugin.yaml` and no Python plugin code, because Hermes loads `mcp.json` and `skills/` from a portable package directly. One install ships:

- `mcp.json`: starts Calm Toad's own built-in MCP server over stdio (`calmtoad --mcp-stdio`) through a small launcher, `bin/calmtoad-mcp`, that finds the installed Calm Toad executable.
- `skills/calmtoad-technical-seo-audit/`: the audit workflow, from starting a crawl to reading findings, URL evidence and exporting a report. Includes tool and setup references.
- `skills/calmtoad-accessibility-audit/`: browser-rendered crawls with accessibility checks, reading the accessibility findings and evidence, and verifying fixes.

## What you get

All 17 Calm Toad MCP tools, with their original names under the `mcp__calmtoad__` prefix:

- Crawl: `start_crawl`, `get_crawl_status`, `cancel_crawl`, `list_runs`
- Results: `get_crawl_summary`, `next_actions`, `list_findings`, `get_finding_evidence`, `list_pages`, `list_links`, `compare_runs`, `check_bot_access`
- Reports: `get_audit_report`, `export_agent_brief`, `export_crawl`, `get_export_status`
- Guides: `get_seo_skill`, which loads Calm Toad's six bundled workflow guides

See [skills/calmtoad-technical-seo-audit/references/tools.md](skills/calmtoad-technical-seo-audit/references/tools.md).

## Install

From the plugin catalog, once listed:

```bash
hermes plugins install calmtoad
hermes plugins enable calmtoad
```

Or straight from this repository:

```bash
hermes plugins install https://github.com/abrudtkuhl/hermes-plugin-calmtoad --no-enable
hermes plugins enable calmtoad
```

Source: https://github.com/abrudtkuhl/hermes-plugin-calmtoad

Start a new Hermes session so the MCP tools load. Skills show up in `skills_list` as `calmtoad:calmtoad-technical-seo-audit` and `calmtoad:calmtoad-accessibility-audit`.

## Set up Calm Toad

1. Install Calm Toad from https://calmtoad.com.
2. Open Calm Toad, choose **Tools > AI Connections**, and turn on **Enable AI access**.
3. Ask Hermes: "Use Calm Toad's technical SEO audit skill to audit https://example.com."

The launcher looks for Calm Toad in this order:

1. `CALMTOAD_BIN`, if set to the absolute path of the executable.
2. `calmtoad` on PATH.
3. macOS: `/Applications/Calm Toad.app/Contents/MacOS/calmtoad`, then the same under `~/Applications`.
4. Linux: `~/.local/bin/calmtoad`, `$CALMTOAD_PREFIX` or `~/.local/opt` under `calmtoad/Calm Toad/Calm Toad`, then `/usr/local/bin/calmtoad`.

Check what it finds:

```bash
./bin/calmtoad-mcp --locate
```

Supported platforms: macOS and Linux. The launcher needs `python3` (3.9 or newer) on PATH. On Windows, point a `config.yaml` `mcp_servers.calmtoad` entry at `Calm Toad.exe`; see [references/setup.md](skills/calmtoad-technical-seo-audit/references/setup.md).

## Disclosure

- The plugin runs one local process: the installed Calm Toad executable with `--mcp-stdio`. The launcher only locates that executable and hands over. It does not download, install or update anything.
- Crawls are made by the Calm Toad desktop app, and only to the site you ask it to crawl. Calm Toad collects no telemetry, analytics or crash reports. This plugin adds none.
- Crawl results stay on your computer. `export_crawl` writes a CSV or HTML file only when asked, to a path you choose or through Calm Toad's save dialog.
- `start_crawl` makes Calm Toad fetch pages from the target site, and `cancel_crawl` stops a crawl. While Calm Toad is open with AI access on, it does not ask for a separate approval before an AI-started crawl.
- No credentials or API keys are needed. The plugin does not read Calm Toad's session file; Calm Toad's own adapter does that.
- Calm Toad itself is GPL-3.0-only and is not bundled here. This plugin only talks to it over MCP.

## Test

```bash
HERMES_AGENT_REPO=/path/to/hermes-agent PYTHONPATH=/path/to/hermes-agent python -m pytest -q
hermes plugins validate .
```

Set `CALMTOAD_TEST_BIN` to a Calm Toad 0.30+ executable to also run the tests against the real MCP server.

## License

MIT. See [LICENSE](LICENSE).
