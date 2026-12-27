# Choose the apps you use

Open NukeMCP > MCP on the Nodes toolbar. Enable connection if prompted. Pick an app from Add an agent. This checks its current configuration and remembers the card. Add another app whenever you need one. Adding a card does not write to that app's files.

Close the app before using Install. A matching entry needs no repair. Test connection checks server startup, tool discovery and a read from Nuke using a separate client. Confirm live access inside the app with a node-list request.

More options on a card lets you inspect, repair, remove or roll back configuration changes. Hide this agent keeps the connection in place and removes the card from view. Choose the app again to restore it.

Start Server opens a private check. Stop Server closes that check. Each external app manages its own session. Show advanced reveals the server Python, restart, logs, runtime information and diagnostic actions. Copy configuration copies the last inspected JSON entry. Codex stores TOML, so use Install to write the correct format.

See [client instructions](MCP_SETUP.md), [OpenCode](OPENCODE_SETUP.md) and [troubleshooting](TROUBLESHOOTING.md).
