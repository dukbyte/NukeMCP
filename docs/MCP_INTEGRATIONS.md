# MCP integrations

Open NukeMCP > MCP on the Nodes toolbar. Choose the external server
environment's Python, enable the OS vault Bridge and use Start Server.
This opens a private diagnostic SDK session over STDIO. Test Connection
checks readiness again. Stop Server closes only this session. Restart
Server reopens it. Each agent launches its own child and can operate
while the panel test is stopped. Open Logs shows this panel's recent events.
Copy diagnostics copies runtime, state and timing without configuration.

Use View Configuration on a card to check detection, file location and
entry match. Copy Configuration copies the last inspected expected entry
as JSON for inspection. Codex stores TOML. Use Install Configuration to
perform the actual format-aware edit. Close clients first. Confirm repair
only if replacing the named entry is intended. Test Connection on a card
runs the expected server independently. Confirm the client in its own UI.

See [client-by-client commands](MCP_SETUP.md), [OpenCode](OPENCODE_SETUP.md)
and [troubleshooting](TROUBLESHOOTING.md).
