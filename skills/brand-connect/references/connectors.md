# Connectors (MCP) the workflow uses

A connector is a service the client signs in to inside Claude. There is no key file for it, and `connect_check.py` cannot see it: **Claude checks each one in the session**, with a read-only call, and reports the result. Never connect, enable or sign in on the client's behalf without their yes; a sign-in is always the client's own.

Evidence tags: **seen here** = the connector was connected in the session where this was written (2026-11-15); **named** = a skill's text names it but it was not installed there; **not found** = the connector directory had no entry by that name.

## How Claude verifies (do this first)

1. Call `mcp__ccd_connectors__session_connectors_status` (Claude desktop). It lists every connector with `connected | needs_auth | failed | disabled | pending`. In Claude Code in a terminal, the client types `/mcp` instead.
2. For each connector below the client bought, run its read-only test. A `needs_auth` row can only be signed in by the client (they use `/mcp` or Settings > Connectors); say so and wait.
3. Report one table: connector | status | test result | what it unlocks. A connector that is `disabled` can be turned on only with the client's approval.

## The list

| Connector | Why this one (what needs it) | How the client connects it | Read-only test | Evidence |
|---|---|---|---|---|
| **Google Drive** | `content-writer` builds the monthly content playbook as a private Google Sheet through the Drive and Sheets connectors (Apps Script is only the fallback). | Settings > Connectors > Google Drive, sign in with the client's Google account. | `list_recent_files` with `pageSize` 1 and `excludeContentSnippets` true (lists, changes nothing). Report only that it answered; never repeat the file's name or owner back. | seen here: connected |
| **Google Sheets** | Same step: writes and reads the playbook sheet. | Settings > Connectors > Google Sheets, same Google sign-in. | Status says `connected`; once the playbook sheet exists, `get_spreadsheet` on its id. (No sheet id exists on a new client, so the status row is the test until then.) | seen here: connected |
| **Apify** | `content-strategy` pulls competitor reels with transcripts by calling an Apify actor through the MCP (step 1B). Most other scraping goes through the Apify key, so the MCP is **needed for that step only if the key route is not used**. | Install the Apify plugin: in Claude Code, add the Apify marketplace, install the plugin, then `/mcp` > `plugin:apify:apify` > Enable > Authenticate. For claude.ai or the desktop app follow https://docs.apify.com/integrations/claude-ai. | `fetch-actor-details` for `apify/instagram-post-scraper` (reads the actor page, costs nothing). | seen here: connected (as a desktop extension) |
| **Muapi** (only if the client chose it as their render platform) | `render-provider`'s Muapi adapter (image, image-edit, image-to-video, balance) runs through this connector instead of a key. | Settings > Connectors > Muapi, then the client signs in. | `muapi_account_balance` (reads the balance, spends nothing). | seen here: listed, disabled |
| **HeyGen** (only if the brand makes AI presenter reels, `talking-head-render`) | `/brand-edit` gets the talking clip through it (`render-provider` `references/providers.md`, HeyGen). | Settings > Connectors > HeyGen, then the client signs in to their own HeyGen account. A paid plan is the client's to buy: the Free plan is for tests. | `get_account_info` (plan and what is left; spends nothing). Report the plan and what is left, never the name or email. | seen here: connected, Free plan (2026-12-03) |
| **Browser** (built-in browser pane, or the Chrome extension) | `notebooklm`, `browser-skill`, and any step where the client signs in to a site themselves. | Built in to the desktop app; the Chrome extension is the alternative. | `tabs_context` (lists tabs, opens nothing). `browserOpen: false` means the browser is available but not open yet; that is a pass, not a failure. | seen here: built-in browser available |
| **Google Ads, Google Analytics 4, Search Console, LinkedIn Ads** | `google-ads`, `google-ads-audit`, `google-ads-copy`, `youtube-ads`, `google-analytics`, `search-console`, `linkedin-ads` all say they run on whatever connector is connected and read live account data; `linkedin-ads` says it falls back to a pasted export; I did not check what the others do without one. | One sign-in per client account. The skills do not name one vendor. A connector-directory search on 2026-11-15 found **no Google or LinkedIn first-party connector**; third-party multi-platform ones exist (Adspirer, Windsor.ai, Supermetrics, Toffu). They are paid third parties: the client picks, and sees the price and data access before connecting. | Each skill's own first step lists the accounts (read-only). Say "not verified" until one is connected. | named; not installed in the test session; first-party: not found |
| **scheduled-tasks** | The monthly routine (`routine-runner/references/scheduled-task-prompt.md`) runs on a schedule. Only for clients who buy the routine. | Part of the desktop app. | `list_scheduled_tasks` ("no scheduled tasks" is a pass: the connector answered). | seen here: connected |

Not needed by any skill (do not ask a client to connect): Composio, claude-mem, Canva, Gamma, Trello.

## Honest limits

- The test proves the connector answers now. It does not prove the client's account has the right permissions; the first real read does.
- If a connector the client bought is missing, the dependent skill stops with a plain message. It does not guess or substitute another service.
