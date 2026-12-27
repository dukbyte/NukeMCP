# Connect local MCP clients

Use the README plugin and server installation on the same workstation under
the same OS login. Exit the isolated test session first. Open a disposable
script in GUI Nuke. Use the NukeMCP toolbar icon > the MCP tab.
Under Show advanced, check the external server Python if you use a custom location.
Click Enable connection if shown. A working listener reports 127.0.0.1:54831.

On macOS/Linux create the server with python3 -m venv ~/.nukemcp/server
and run ~/.nukemcp/server/bin/python -m pip install '.[server]'.
For keychain support both interpreters need the native keyring backend.
Alternatively set NUKEMCP_TOKEN to the same random ASCII secret of at least
32 characters in both process environments. Use a different NUKEMCP_PORT
for each concurrent session. Restart both processes after changing either.
Do not set a token in an agent prompt or paste it into a config example.

See [OpenCode v2](OPENCODE_SETUP.md) for global and project JSONC configuration.

## Roto outlines

Update **both** the server and plugin, restart Nuke and restart the MCP client. Use a disposable comp and a root-level image source. The following checks work with any client that exposes local review tools.

1. Ask for `roto_get_capabilities` with `{"source":"Read1"}`. Check the image size and current frame. Detection looks at registered OFX identifiers, loaded node classes and known Mocha Pro menu scripts. It never launches a plugin during discovery. A matching class does not verify licensing. An unrecognized build may require native Roto.
2. Describe the subject and provide a usable reference or ordered points. Coordinates are full image pixels measured from the lower left. A zoomed or cropped Viewer screenshot needs mapping to the source first. Image capture has separate permissions.
3. Request `roto_create` using the reported frame and source. For example, on frame 1001 of a 1920 by 1080 plate use

```json
{
  "source": "Read1",
  "frame": 1001,
  "name": "Sign",
  "backend": "auto",
  "points": [[200, 250], [640, 250], [630, 490], [210, 480]],
  "snap": "off"
}
```

4. Open **Review > Review next edit**. Inspect the vertex list under Details. Roto always requires confirmation. Changing the current frame while waiting invalidates the proposal. Poll `nuke_review_status` with the receipt ID.
5. With `auto`, a recognized Mocha Pro OFX class takes priority. Check the new node's input. Accept the optional clipboard prompt and launch Mocha Pro from that node. Match the source frame visually since Mocha uses clip-relative frame indices. In **View > Python Script Editor**, inspect the script, run it once, verify the new Bezier layer, then save and close Mocha. This uses the [Boris FX Python API](https://borisfx.com/documentation/mocha/2026.5.0/python-guide/). The receipt says `shape_created: false` because NukeMCP cannot verify edits inside Mocha. If the editor or license is unavailable, undo the setup and retry with `backend: "nuke"`.
6. Without a recognized plugin, or with `backend: "nuke"`, check the named closed shape in the new Roto node. Move its points and inspect the matte. One Undo immediately after creation should remove the new node. An explicit `backend: "mocha"` fails if the class is missing.

Use 3 to 128 distinct vertices in order. Leave the last edge to NukeMCP. For optional local refinement choose `red`, `green`, `blue` or `alpha` for `snap`. Each vertex searches up to four pixels across the outline for contrast. Flat areas keep the guide position. Sampled values and adjusted coordinates stay local. Check nearby high-contrast details for unwanted shifts. The result is a static starting shape with no automatic tracking or frame range restriction.

## Repeat for each client

1. Close the client. Choose Add an agent, then More options > View config. See Show advanced for details. Detection uses PATH or known Desktop locations.
   A GUI launched without your shell PATH can miss installed tools.
2. Install adds the user-level nukemcp entry. View config shows expected command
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

For other local hosts use the absolute Python command shown by View config with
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

Open Review > Refresh, check client and plan, then Review next edit.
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
