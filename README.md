# NukeMCP

**An MCP-powered AI integration for Foundry Nuke, NukeX, and Nuke Studio.**

NukeMCP aims to let an AI assistant inspect and operate Nuke through a carefully controlled bridge, starting with node-graph workflows and growing toward timeline operations, 3D workflows, and developer tooling for Gizmos and plugins.

## Install the standalone NukeMCP 0.9.0

For an existing installation, close Nuke and copy the **contents**
of the new NukeMCP folder into the old plugin directory. Its existing
init.py path can stay unchanged. Keep a backup and enable only one copy.
For a fresh installation follow these steps.

1. Exit all Nuke sessions. Back up your user startup scripts. Disable previous
   NukeMCP loader entries in init.py, menu.py or NUKE_PATH, leaving other plugins alone.
2. Extract [NukeMCP.zip](NukeMCP.zip) into your .nuke directory.
   Check that `.nuke/NukeMCP/menu.py`, `NukeMCP.png` and the folder
   `nukemcp_dock` sit together. Do not overwrite your own menu.py.
3. Add this once to your user `.nuke/init.py`:

```python
import nuke
nuke.pluginAddPath("./NukeMCP")
```

4. Restart Nuke. Look for the teal icon in the left Nodes toolbar. Settings shows **NukeMCP 0.9.0**.
   To confirm the loaded directory in Nuke's Script Editor, run
   `print(getattr(nuke, "_nukemcp_dock_path", "Plugin loader did not run"))`.
   Use one loader only. The right pane contains Chat, History, Review, MCP and Settings.

## Connect an agent

[Window and History](docs/NUKE_WINDOW.md) | [MCP controls](docs/MCP_INTEGRATIONS.md) | [OpenCode v2](docs/OPENCODE_SETUP.md) | [Troubleshooting](docs/TROUBLESHOOTING.md)


Install the external server on the Nuke workstation with Python 3.11 or newer.
From the repository root in PowerShell run

```powershell
py -3.11 -m venv "$HOME\.nukemcp\server"
& "$HOME\.nukemcp\server\Scripts\python.exe" -m pip install ".[server]"
```

Choose an installed Python version if different. Restart the server after upgrades.
In the MCP tab enable the local Bridge, select a client,
check View Configuration, Install Configuration and Test Connection. Restart your client and request node_list.
No cloud server or in-panel provider account is required for local MCP.
Your chosen agent may charge for its own inference.

* [Client configuration, diagnostics and approvals](docs/MCP_SETUP.md)
* [Windows test procedure](WINDOWS-TEST.md)
* [Architecture](docs/ARCHITECTURE.md) and [baseline audit](docs/ARCHITECTURE_AUDIT.md)
* [Optional chat](docs/AI_PROVIDERS.md) and [authentication](docs/AUTHENTICATION.md)
* [Privacy and permissions](docs/SECURITY.md)
* [Build and tests](docs/DEVELOPMENT.md), [roadmap](docs/ROADMAP.md) and [file changes](docs/CHANGES.md)

## Contributing

This project is in an early prototype stage. Before contributing:

1. Open an issue describing the feature or bug.
2. Include your OS, Nuke version, and relevant logs.
3. Avoid submitting project files or footage that you do not have permission to share.
4. Keep changes small and testable.

Contribution guidelines and issue templates can be added as the project matures.

## License

No license has been selected yet. Until a license is added to this repository, all rights are reserved by the copyright holder. Do not assume the code is available for reuse, redistribution, or commercial use.

## Disclaimer

NukeMCP is an independent community project and is not affiliated with, endorsed by, or supported by Foundry. Foundry and Nuke are trademarks of their respective owners.
