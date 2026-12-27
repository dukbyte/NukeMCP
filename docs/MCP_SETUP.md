# Connect local MCP clients

Use the README plugin and server installation on the same workstation under
the same OS login. Exit the isolated test session first. Open a disposable
script in GUI Nuke. Use the NukeMCP toolbar icon > the MCP tab.
Choose the absolute path to the trusted external virtual environment Python.
Enable local Bridge with OS vault. A working listener reports 127.0.0.1:54831.

On macOS/Linux create the server with python3 -m venv ~/.nukemcp/server
and run ~/.nukemcp/server/bin/python -m pip install '.[server]'.
For keychain support both interpreters need the native keyring backend.
Alternatively set NUKEMCP_TOKEN to the same random ASCII secret of at least
32 characters in both process environments. Use a different NUKEMCP_PORT
for each concurrent session. Restart both processes after changing either.
Do not set a token in an agent prompt or paste it into a config example.

See [OpenCode v2](OPENCODE_SETUP.md) for global and project JSONC configuration.

## Repeat for each client

1. Close the client. Select it and press View Configuration. Look at detected, path,
   exists and installed. Detection uses PATH or known Desktop locations.
   A GUI launched without your shell PATH can miss installed tools.
2. Install adds the user-level nukemcp entry. View Configuration shows expected command
   and args. The helper uses parsed file edits so it can check conflicts,
   validate unrelated settings and restore the original bytes. Update or
   Repair replaces the named entry only after confirmation. Invalid JSON,
   duplicate keys and unsupported JSON comments outside OpenCode require manual correction.
   Remove requires a matching entry. Rollback requires a matching backup
   from the last edit. Use Remove for a first installation in a new file.
3. Test launches an independent SDK client with the expected command.
   Launched checks process creation, handshake checks MCP initialization,
   discovered checks tools, bridge checks authenticated RPC, ready checks
   the live host and node_list. Verify version, PID, permission and node
   count. An inherited environment in this test may differ from the client.
4. Start the actual client and check its server list using the table.
   Accept only the intended local server. Run the prompt below in that client.

| Client and documentation | User file | Client check |
| --- | --- | --- |
| [Codex CLI and IDE](https://developers.openai.com/codex/mcp/) | $CODEX_HOME/config.toml or ~/.codex/config.toml, mcp_servers.nukemcp | Run codex mcp list, then /mcp in Codex or reload the IDE and inspect MCP settings |
| [Claude Code](https://code.claude.com/docs/en/mcp) | ~/.claude.json, mcpServers.nukemcp, stdio | Run claude mcp list and /mcp in Claude Code |
| [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | %APPDATA%/Claude/claude_desktop_config.json or ~/Library/Application Support/Claude/claude_desktop_config.json | Fully quit, restart, inspect Settings > Developer and the chat tool picker |
| [Antigravity](https://antigravity.google/docs/settings/) | ~/.gemini/config/mcp_config.json | Run agy and /mcp. Verify the global server and avoid duplicate workspace names |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) | ~/.gemini/settings.json | Run gemini mcp list and /mcp inside Gemini |

For other local hosts use the absolute Python command shown by View Configuration with
arguments ["-I", "-m", "nukemcp.server"] and STDIO. Each host launches its
own process. For a terminal equivalent use the installed environment

    python -I -m nukemcp.integrations codex status
    python -I -m nukemcp.integrations codex install
    python -I -m nukemcp.integrations codex test

Substitute claude, desktop, antigravity or gemini. For update, remove, repair
and rollback add --confirm after inspecting status.

## Live acceptance

> Use nukemcp to call nuke_get_connection_status and node_list. Report the
> Nuke version, PID and node count. Make no changes.

Add a Blur manually. Repeat and verify the count increases by one. Exit
Nuke and repeat to check the offline error. Restart Nuke with matching
credentials and repeat without restarting the agent. For a second client,
repeat the same reads while the first remains connected.

With NUKEMCP_PERMISSION=review (default on both sides) request

> Call node_create with target Blur once. Give me the pending receipt ID
> and wait for my confirmation. Do not retry.

Open Review > Refresh, check client and plan, then Review pending request.
Reject first. Ask for nuke_review_status with the ID and check node_list.
Repeat and approve once. Verify one new disconnected Blur in Nuke and via
node_list. Undo in Nuke. Approval expires after five minutes. Never retry
an uncertain mutation before inspecting the graph. On a disposable copy
only, separately test destructive permission and reject project_save.
Restore review permission afterward.

## Optional remote Streamable HTTP

Install ".[server,http]". Supply NUKEMCP_ISSUER, NUKEMCP_JWKS and
NUKEMCP_RESOURCE as HTTPS URLs from your OAuth administrator. Resource
must be exactly https://your-host/mcp with your actual hostname. Run

    python -I -m nukemcp.server --transport streamable-http --port 8765

Terminate TLS at a trusted reverse proxy forwarding /mcp and protected
resource metadata to 127.0.0.1:8765. Preserve Host, Origin and Authorization,
disable request-body/token logging, enforce rate limits and allow only
authorized clients. Use your host's Streamable HTTP connector at the
resource URL. The issuer must support the client's OAuth workflow and issue
RS256 JWTs with matching iss and aud, exp, sub, client_id and scope nuke.read.
Check unsigned requests fail, valid clients initialize and edits are absent.
HTTP is stateless and read-only. Never forward the Bridge port. No public
deployment or third-party OAuth issuer was tested.
