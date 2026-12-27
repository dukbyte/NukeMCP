# Nuke workstation test

Extract NukeMCP-Windows-Test.zip into a fresh folder. Use Python 3.11+
and close existing sessions. Disable duplicate NukeMCP startup entries
temporarily after backing up startup scripts. Open PowerShell there.

    .\Test-NukeMCP.ps1 -NukePath 'C:\Program Files\Nuke15.1v3\Nuke15.1.exe'

The script installs the server in .probe-venv, adds plugin to NUKE_PATH
for this launch, selects a random port, ephemeral credential and read-only
MCP access. Wait for the graph, then press Enter in PowerShell. Check
NukeMCP-report.json. Share only the redacted report. It contains process
and version metadata. Close this test session before normal integration.

For ongoing use follow README.md. In the test archive copy the contents
of plugin into .nuke/NukeMCP instead of extracting a separate plugin ZIP.
Follow [the per-client checklist](docs/MCP_SETUP.md) for actual client
discovery, rejection and approval. Repeat on NukeX and Nuke Studio with
a comp open. Record OS, host version, client version, tool names, count
before and after approval, and sanitized error codes. Do not send scripts,
config backups, credentials or chat databases.
