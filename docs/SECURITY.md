# Trust boundaries

Only install the plugin and external Python from sources you trust. A client
with Bridge credentials can read names, settings and project paths and may
send them to its model. Anyone running as your OS user may be able to read
your vault. Limit local access. Loopback challenge authentication provides
integrity, not encryption. Never expose port 54831 externally.

NUKEMCP_PERMISSION applies independently to MCP and the Bridge. Use read
for inspections, review for proposed edits (default), destructive for
additional save, delete, group and capture proposals. Direct node creation commands typed in Auto run locally without confirmation. Provider and external agent proposals require approval by default. Review > Auto-accept edits lets all authenticated clients and new Chat replies edit the graph, including replacing connections, for the current Nuke process. This setting survives closing the dock and switching scripts. Turn it off before opening untrusted projects. It never elevates MCP permissions or approves existing queued changes, save, deletion, grouping, capture or file exports.
Verify the plan, inputs, selection and project before approving. Clients
share the same graph. Reinspect after timeouts. Back up projects separately.
A save creates a sibling backup. Graph operations can trigger existing
Nuke callbacks or partially change the script. Use trusted scripts.
Review captures for private pixels. Decline unexpected requests.

The vault uses Windows Credential Manager, macOS Keychain or Secret Service.
Forget the Bridge credential and restart sessions to rotate it. Clear any
environment override separately. API keys are optional vault entries.
OAuth tokens are session-only. No credentials belong in QSettings.
Keep configuration backups beside client files private as they may include
unrelated credentials. Close clients before writing. Concurrent external
writers and custom ACLs require extra care. No project overrides are edited.

History under ~/.nukemcp/history.sqlite3 and exports contain plaintext
conversation content. Known active credentials and common key patterns are
filtered on chat save. Free text cannot be reliably sanitized. Never paste
credentials or sensitive project data. Delete is logical, not secure erasure.
Selection sharing is opt-in. Manual handoff uses the system clipboard.
Treat all model responses as untrusted. No generated code is run.
