# NukeMCP

**An MCP-powered AI integration for Foundry Nuke, NukeX, and Nuke Studio.**

NukeMCP aims to let an AI assistant inspect and operate Nuke through a carefully controlled bridge, starting with node-graph workflows and growing toward timeline operations, 3D workflows, and developer tooling for Gizmos and plugins.

## Install the standalone NukeMCP 0.4.0

For an existing 0.3.1 installation, close Nuke and copy the **contents**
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

4. Restart Nuke. Look for the teal icon in the left Nodes toolbar or
   **Window > Custom > NukeMCP**. Settings shows **NukeMCP 0.4.0**.
   To confirm the loaded directory in Nuke's Script Editor, run
   `print(getattr(nuke, "_nukemcp_dock_path", "Plugin loader did not run"))`.
   If the old top-level menu remains, check for another startup entry.
   To uninstall, remove the added path and restart.

The standalone folder runs the UI without the repository. For external MCP
clients, install the server separately as below and share a token. Skip
the NUKE_PATH line if the dock is already registered in init.py.

## Developer checkout and server setup

From the repository root in PowerShell, use a Python 3.10+ environment
for the optional MCP SDK. Python 3.14 was used for development.
After changing the source, run `python build_plugin.py` to refresh plugin/ and the ZIP.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[server]"
$env:NUKEMCP_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$env:NUKE_PATH = (@((Resolve-Path .\plugin).Path, $env:NUKE_PATH) | Where-Object { $_ }) -join ";"
& "C:\Program Files\Nuke15.1v3\Nuke15.1.exe"
```

For 17.0v3 use `C:\Program Files\Nuke17.0v3\Nuke17.0.exe`.
Test one instance at a time. The environment changes last for this shell.
Close the launched apps and shell to revert. Startup files are untouched.

Click the teal NukeMCP icon in the left Nodes toolbar and open **Chat**, run `/status`, select a Blur node and check
`/selection` and `/nodes`. Use `/clear` to reset history. The dock targets the Properties pane. If that pane is missing, use Nuke's
Pane menu to open NukeMCP in your preferred pane and save the layout.
The new panel still needs real Nuke testing.

See the [Windows acceptance checklist](WINDOWS-TEST.md) for sample edits.

### ChatGPT sign-in on the Nuke workstation

1. Install [Codex CLI](https://developers.openai.com/codex/cli/) on that computer.
   With Node.js and npm available, run `npm install -g @openai/codex`.
   Check `codex --version` and restart Nuke so it inherits PATH.
2. Choose Settings > ChatGPT (Codex) > Connect. Use Browser or Device code.
   Enter credentials only on OpenAI's sign-in page. Never share login codes.
   If device login is disabled for your account, use Browser.
3. Leave Model ID empty for the Codex default. Save and return to Chat.
   The embedded assistant uses the Codex app server directly. It works with
   the external MCP bridge offline. It requires a plan with Codex access.
4. Try "Create a Blur node". A recognized single-operation JSON response
   shows Review suggested edit. Inspect the proposal before accepting.
   A prose response will leave the graph unchanged.
5. In Settings, Refresh usage reads the Codex account and limit windows.
   Last-request tokens include context. The countdown uses the provider reset
   timestamp. The plugin cannot infer account-wide ChatGPT token totals,
   exact tokens left, or when future requests will exhaust a quota.
   After restarting Nuke use Refresh usage to check an existing sign-in.

The plugin uses a separate Codex profile in `~/.nukemcp/codex`.
Codex manages its credential storage, which can include local auth.json.
Keep this folder private and use Sign out on shared machines. Never copy
it into the plugin distribution. ChatGPT login and usage are provided via
[Codex App Server](https://developers.openai.com/codex/app-server/).
Claude Code, Gemini CLI and Higgsfield entries open external setup guides.
Their subscription logins stay with the respective clients.

### In-Nuke chat

Choose **Settings** from the left toolbar icon or the panel tab.
Pick a provider and enter its model ID or choose a previously saved ID.
Save to apply immediately and reset the model conversation. Saved preferences
override NUKEMCP_PROVIDER and NUKEMCP_MODEL defaults. Outside ChatGPT, a blank model leaves
local commands available. The checkbox controls selection sharing (off by
default). Set cloud keys in the environment before starting Nuke.
The panel stores preferences in per-user Qt settings without API keys.
Chat works independently of the MCP bridge.

| Provider | Requirements |
| --- | --- |
| openai | OPENAI_API_KEY and a Chat Completions compatible model |
| anthropic | ANTHROPIC_API_KEY and a Claude Messages model |
| gemini | GEMINI_API_KEY and a compatible Gemini model |
| ollama | Ollama on 127.0.0.1 port 11434 |
| lmstudio | LM Studio local server on 127.0.0.1 port 1234 without auth |

API billing is separate from client subscriptions. Keep API keys out
of scripts and settings files. Nuke plugins can read process environment
variables. Use trusted plugins only. Free text sends recent conversation
and, when enabled, up to 50 selected node names and classes to the displayed provider.
Graph proposals require explicit review. To review a structured edit directly, type
`/propose {"action":"create","target":"Blur"}` in Chat.

### Connect an MCP client

Configure a stdio server with the absolute path to
`.venv\Scripts\nukemcp-server.exe` as its command, no arguments.
Launch the client from the same PowerShell so it inherits NUKEMCP_TOKEN,
or supply the identical secret through its private environment settings.
Keep the token out of source control. The client may forward tool results
to its AI provider. Only connect trusted clients.

For [Codex](https://developers.openai.com/codex/mcp/), add to
`~/.codex/config.toml` using the actual absolute path:

```toml
[mcp_servers.nukemcp]
command = 'C:\Users\Pouya\.nuke\NukeMCP\.venv\Scripts\nukemcp-server.exe'
env_vars = ["NUKEMCP_TOKEN", "NUKEMCP_PORT"]
```

For [Claude Code](https://code.claude.com/docs/en/mcp), run from the
checkout in the shell containing NUKEMCP_TOKEN:

```powershell
claude mcp add --transport stdio nukemcp -- "$((Resolve-Path .\.venv\Scripts\nukemcp-server.exe).Path)"
claude
```

Use `nuke_propose_edit` to request one change. Open **NukeMCP > Review edit**
to approve or reject it. A pending result only confirms queuing.
Supported root-level targets are Blur, Grade, Transform, Merge2 and NoOp.
Supported changes include create, move, connect, disconnect and static
Blur size, Grade gamma or Transform rotate. Use Nuke Undo to reverse edits.
No automatic saving, deletion, arbitrary scripts or multi-edit transactions.

Try `nuke_status`, `nuke_nodes` and `nuke_selection`. The bridge listens
on 127.0.0.1:54831. Set NUKEMCP_PORT in both environments to change it.
Missing tokens or occupied ports leave chat available with a warning.
Run the full test suite with
`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.

## Repository description

Suggested GitHub repository description:

> **MCP-powered AI assistant for Foundry Nuke — automate node graphs, inspect projects, and build VFX workflows through natural language.**

Optional topics:
`mcp`, `model-context-protocol`, `foundry-nuke`, `nuke`, `nuke-python`, `vfx`, `compositing`, `python`, `automation`, `ai-assistant`

## Vision

NukeMCP is designed to connect an MCP-compatible AI client to a running Nuke session. The long-term goal is to support:

- Inspecting the current project, nodes, connections, settings, and selection.
- Creating, configuring, connecting, organizing, and validating node graphs.
- Performing timeline and editorial operations in Nuke Studio / Hiero.
- Helping develop, test, and manage Gizmos and Python plugins.
- Retrieving version-specific Foundry documentation and examples.
- Building repeatable VFX workflows from natural-language instructions.

The first functional milestone is **Node Graph Control**.

## Architecture

The intended architecture separates the AI client, MCP protocol, and Nuke's embedded Python runtime:

```text
MCP-compatible AI client (e.g. ChatGPT)
                  |
                  | MCP transport
                  v
          NukeMCP MCP Server
                  |
                  | authenticated local bridge protocol
                  v
          NukeMCP In-Nuke Bridge
                  |
                  | Nuke Python API / controlled UI automation
                  v
       Foundry Nuke / NukeX / Nuke Studio
```

### Why use an in-Nuke bridge?

Nuke provides its own embedded Python environment and runtime modules. The `nuke` module should not be imported into an unrelated system Python process. NukeMCP loads a small Bridge inside Nuke (using its startup/plugin mechanism) and communicate with it from a separate MCP server.

Nuke UI and graph mutations must be dispatched safely to Nuke's main thread. The bridge/server boundary will use validated, structured requests and responses.

## Current prototype: Environment Discovery

The current code can:

- Identify the operating system and Python runtime.
- Search common Nuke installation locations.
- Check `PATH` and Windows uninstall registry entries where available.
- Detect running Nuke-family processes on a best-effort basis.
- Locate the current user's `.nuke` directory.
- Print a proposed, read-only Bridge installation plan.
- Export a JSON discovery report.

**The scanner does not install NukeMCP, edit startup scripts, or modify your Nuke environment.**

## Requirements

- Windows 11, Linux, or macOS.
- Python 3.9 or newer.
- No third-party Python packages are required for the discovery prototype.

Nuke itself is not required to run the scanner. A Nuke installation is needed for Bridge integration and testing.

## Quick start

### 1. Download the repository

Clone it:

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/NukeMCP.git
cd NukeMCP
```

Or download the repository ZIP from GitHub and extract it.

Replace `YOUR-GITHUB-USERNAME` with your GitHub username.

### 2. Run the environment scanner

```bash
python -m nukemcp
```

On some systems, use `python3`:

```bash
python3 -m nukemcp
```

### 3. Export a JSON report

```bash
python -m nukemcp --json-report nukemcp-report.json
```

### 4. Show detailed search locations

```bash
python -m nukemcp --verbose
```

### 5. Run the tests

From the repository root:

```bash
python -m unittest discover -s tests -v
```

## Platform notes

### Windows 11

Run from PowerShell or Windows Terminal:

```powershell
py -3 -m nukemcp
```

The scanner checks common `Program Files` locations, `PATH`, and available Nuke-related Windows uninstall registry entries.

Foundry installations may use versioned directories such as:

```text
C:\Program Files\Nuke17.1v1\
```

The exact folder name depends on the installed release and installer.

The user plugin directory is normally:

```text
%USERPROFILE%\.nuke
```

Foundry's `HOME` environment variable can affect the user directory resolution.

### Linux

```bash
python3 -m nukemcp
```

The scanner checks common locations such as `/usr/local`, `/opt`, `/usr`, and `PATH`.

Linux Nuke installations can use custom prefixes or be installed in the installer's current working directory. Therefore, a scan cannot guarantee discovery of every installation.

The usual user plugin directory is:

```text
~/.nuke
```

### macOS

```bash
python3 -m nukemcp
```

The scanner checks `/Applications`, `~/Applications`, and `PATH` for Nuke-family application bundles.

The usual user plugin directory is:

```text
~/.nuke
```

## Roadmap

### Phase 1 — Environment discovery

- [x] Cross-platform scanner foundation.
- [x] Common installation-path discovery.
- [x] `.nuke` user directory discovery.
- [x] Running process detection (best-effort).
- [x] Read-only installation plan.
- [ ] Validate detection on real Windows, Linux, and macOS workstations.

### Phase 2 — In-Nuke Bridge

- [x] Bootstrap loaded from Nuke's plugin/startup path.
- [x] Detect Nuke version, runtime, and application mode.
- [x] Authenticated local communication endpoint.
- [x] Command queue and structured request/response messages.
- [x] Main-thread dispatcher for Nuke API and UI operations.
- [ ] Logging, timeouts, cancellation, and error reporting.

### Phase 3 — Node Graph Control

- [ ] Read project information and settings.
- [ ] Inspect selected nodes and node connections.
- [ ] List nodes and retrieve supported knob values.
- [ ] Create and configure approved node classes.
- [ ] Connect and disconnect nodes.
- [ ] Move, label, group, and organize nodes.
- [ ] Validate graph operations and report results.
- [ ] Support undo and safe save workflows.

### Phase 4 — MCP Server

- [ ] Implement MCP tools and resources.
- [x] Connect the MCP server to the local Bridge.
- [ ] Test tools with MCP Inspector.
- [ ] Add permission levels and operation approvals.
- [ ] Connect an MCP-compatible AI client.

### Phase 5 — Workflow intelligence

- [ ] Convert natural-language requests into explicit operation plans.
- [ ] Inspect the current graph before proposing changes.
- [ ] Validate plans before execution.
- [ ] Explain changes and return structured execution summaries.

### Phase 6 — Developer tools and advanced workflows

- [ ] Gizmo development assistant.
- [ ] Python plugin development and testing.
- [ ] Version-aware Foundry documentation retrieval.
- [ ] Nuke Studio / Hiero timeline workflows.
- [ ] Nuke 3D scene workflows.

## Safety and security principles

NukeMCP is intended to be useful without giving an AI unrestricted control of a workstation.

Planned safeguards:

- Read-only inspection should be available separately from modification tools.
- Node classes, knobs, and operations should be validated against allowlists.
- Destructive actions (deleting nodes, overwriting files, installing plugins) should require explicit approval.
- Operations should be logged and return structured results.
- Backups should be created before destructive file changes.
- The local Bridge should bind to localhost and authenticate clients.
- Never expose an unauthenticated Nuke listener directly to the public internet.
- Avoid an unrestricted arbitrary-Python execution tool in the initial implementation.

## Development principles

- Keep the MCP server independent of Nuke's embedded Python runtime.
- Keep OS-specific path logic inside platform modules.
- Use version adapters for Nuke API differences.
- Prefer Nuke's Python API for graph operations; use GUI automation only when necessary.
- Dispatch UI and graph mutations through Nuke's main thread.
- Test pure Python logic with unit tests and Nuke-dependent behavior inside actual Nuke sessions.
- Make installation and uninstallation reversible.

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
