# Calm Toad MCP tools

Calm Toad 0.30.0 lists these 17 tools. Hermes shows them with a prefix, for
example `mcp__calmtoad__start_crawl`.

| Tool | Required args | Read only | Use it to |
|---|---|---|---|
| `start_crawl` | `seed_url`, `request_key` | no | Start a crawl. Options: `page_limit`, `depth`, `capture` (`html` or `browser`), `use_sitemaps`, `check_external_links` (also requests external hosts; ask first), `check_accessibility` (browser only), `extraction_rules`, `urls` |
| `get_crawl_status` | `request_id` | yes | Long-poll a crawl with `wait_seconds` (up to 30) until `done` |
| `cancel_crawl` | `request_id` | no | Ask Calm Toad to stop a running crawl |
| `list_runs` | none | yes | Find the current run and up to three replaced runs |
| `get_crawl_summary` | `run_id` | yes | Outcome, captured pages, counts, coverage, stop reason, AI readiness |
| `next_actions` | `run_id` | yes | Ranked Fix first / Fix next / Polish queue |
| `list_findings` | `run_id` | yes | Findings, filtered by `category` or `filter`, paginated |
| `get_finding_evidence` | `run_id`, `finding_id` | yes | URL evidence for one finding, paginated |
| `get_audit_report` | `run_id` | yes | Markdown audit report inline |
| `export_agent_brief` | `run_id`, `format` (`"markdown"` or `"json"`) | yes | Compact Markdown or JSON brief inline |
| `list_pages` | `run_id` | yes | Captured page inventory, paginated |
| `list_links` | `run_id` | yes | Anchor occurrences; `findings_only: true` for failing checks |
| `compare_runs` | `baseline_run_id`, `current_run_id` | yes | Compare two retained runs |
| `check_bot_access` | none | yes | Per-bot robots.txt AI access matrix for a `run_id` or `robots_txt` |
| `export_crawl` | `run_id`, `format` | no | Write a CSV or HTML file, or open the save dialog if `destination` is omitted |
| `get_export_status` | `export_request_id` | yes | Export state and saved path |
| `get_seo_skill` | none | yes | List or load Calm Toad's six bundled workflow guides |

## Ids

- `start_crawl` returns `request_id` (`crawl-...`) and
  `status.run_id` (`run-...`).
- `request_id` works only with `get_crawl_status` and `cancel_crawl`,
  and only the latest crawl request can be polled.
- Every result tool takes `run_id`.

## Errors

Failures come back as tool errors with
`{"ok": false, "error": {"code", "message", "field"?}}`.

| Code | What to do |
|---|---|
| `mcp_disabled` | Ask the user to open Calm Toad and turn on AI access in Tools > AI Connections |
| `app_not_running` | Ask the user to open Calm Toad |
| `busy` | Another crawl is running. Poll it or ask before cancelling it |
| `stale_run` | The run was evicted or replaced. Call `list_runs` |
