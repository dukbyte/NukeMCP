# OpenCode v2 and NukeMCP

OpenCode as an MCP client is independent of the OpenCode chat provider.
Use the [OpenCode server format](https://opencode.ai/docs/mcp-servers)
and [configuration scopes](https://opencode.ai/docs/config).

1. Install the [plugin and external server](../README.md). Launch GUI Nuke,
   open the left Nodes toolbar > NukeMCP > MCP. Click Enable connection if shown.
2. Choose Add an agent > OpenCode v2. In that card choose Global or select an existing trusted
   project root. View config reports the path and generated entry.
   Global defaults to ~/.config/opencode/opencode.json. The helper respects
   XDG_CONFIG_HOME and OPENCODE_CONFIG. Project scope targets opencode.json
   in the selected folder. Existing opencode.jsonc is supported. Resolve
   ambiguous files before continuing. A project file contains the absolute
   machine-specific Python path. Review it before committing.
3. Close OpenCode, choose Install and confirm. The entry at
   mcp.servers.nukemcp uses type local and a command array containing the
   selected server Python, -I, -m and nukemcp.server. No key is written.
   Use Test Connection for an independent SDK check.
4. In the chosen project run the commands below in the same account.

    opencode --version
    opencode debug paths
    opencode mcp list

Keep the managed service running. Wait several seconds and repeat
**opencode mcp list**. During testing with v2.6.6 the first listing was
empty while the service initialized. Check **opencode debug config** for
the loaded document if necessary. Its output can contain secrets. The
service log under the log directory from debug paths should show
"mcp connected" with server=nukemcp and a positive tools count.

5. Launch opencode. Ask it to call nuke_get_connection_status followed by
   node_list and report the version and node count without editing. Compare
   against the open comp. Close Nuke and repeat to verify offline reporting.

Terminal alternative in PowerShell from the project folder

    $py = "$HOME\.nukemcp\server\Scripts\python.exe"
    & $py -I -m nukemcp.integrations opencode status --project "$PWD"
    & $py -I -m nukemcp.integrations opencode install --project "$PWD"
    & $py -I -m nukemcp.integrations opencode test --project "$PWD"
    & $py -I -m nukemcp.integrations opencode remove --project "$PWD" --confirm

Omit --project and its argument for global scope. Use rollback --confirm
with the same scope for a matching backup. Version 1 uses a different
schema. Upgrade to v2 before configuring. Never add credentials to prompts.
