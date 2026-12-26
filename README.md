# NukeMCP

**An MCP-powered AI integration for Foundry Nuke, NukeX, and Nuke Studio.**

NukeMCP aims to let an AI assistant inspect and operate Nuke through a carefully controlled bridge, starting with node-graph workflows and growing toward timeline operations, 3D workflows, and developer tooling for Gizmos and plugins.

## Install the standalone NukeMCP 0.7.0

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

4. Restart Nuke. Look for the teal icon in the left Nodes toolbar. Settings shows **NukeMCP 0.7.0**.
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

### In-panel AI on the Nuke workstation

Open Settings from the teal Nodes toolbar icon. Browser handoff is optional.
Panel chat works without an external MCP server or NUKEMCP_TOKEN.
Direct ChatGPT, Google Cloud and API providers work without local agents.
Two optional account integrations use official runtimes on the Nuke workstation.

- **ChatGPT / Codex (Business)** uses [Codex App Server](https://developers.openai.com/codex/app-server/)
  and needs Codex on PATH. Verify codex --version on the Nuke computer.
  Choose browser or device sign-in and the Business workspace. Your workspace
  must allow Codex. Device login may require admin enablement. The dedicated
  profile ~/.nukemcp/business-codex can contain sensitive credentials.
  Disconnect detaches the panel only. Use Switch account to replace the login.
- **Gemini / Antigravity** uses Google's [official ACP agent](https://antigravity.google/docs/ide/extensions/acp/).
  Verify agy acp --help on the Nuke computer. Connect uses the agent's current
  login or starts Google authorization if requested by the agent. Type in Nuke
  and read replies there. No browser prompt handoff or token export is used.
  The agent controls its own model, account, quota, hooks and retention.
  Disconnect does not sign out the Google account. Each request starts a
  fresh agent session with recent chat context in a temporary directory.
  The plugin requests sandboxing and declines ACP permission prompts.
  Use trusted runtime configurations. Neither runtime is installed by this ZIP.


- **ChatGPT** opens the system browser for [OpenAI sign-in](https://developers.openai.com/siwc/token-sharing-open-source/sign-in).
  If the browser displays 3p_login_workspace_scope_denied, cancel the pending
  login in Settings and choose **Add account or workspace**. Sign in with an
  authorized account. Each saved registration targets one workspace.
  If a new registration is denied, ask the administrator or OpenAI support
  to check eligibility with the request ID. Business plan access to Codex
  and direct third-party ChatGPT plan access are separate.
  After consent the browser offers a single-use Return to Nuke button for 90 seconds.
  NukeMCP asks Windows to activate Nuke. Switch back manually if focus is blocked.
  Browser authorization is the supported direct login method. Windows uses built-in signature verification.
  Other platforms need Python cryptography in the embedded environment.
  [Plan access](https://developers.openai.com/siwc/quickstart) depends on account
  and app eligibility. This repository has no open-source license or confirmed
  partner approval. Paid inference is unverified. If refused, the separate
  OpenAI API entry supports API billing. Last-response tokens come from the
  Responses API. View limits in ChatGPT Settings. No local reset estimate is shown.
- **Claude / browser** works with your existing web session.
  Choose Use browser handoff, enter a request, then Copy and open. The clipboard
  receives your prompt, instructions and optional selection. Paste in the browser.
  Copy the response and select Import reply from clipboard. JSON edits still require
  review. These options do not authenticate the panel or send requests automatically.
- **Gemini / Google OAuth** uses an [installed desktop OAuth client](https://ai.google.dev/gemini-api/docs/oauth).
  Enable the Generative Language API in your Google Cloud project, configure
  consent and authorized test users, create a Desktop client and download its JSON.
  Select this private file in Settings and review Google's consent screen.
  This grants broad cloud-platform access. Use a dedicated, limited project/account.
  The token is used for Gemini model listing and generation. Cloud billing can apply
  independently of Google AI Pro. Keep client files outside the plugin directory.
- **Higgsfield / account** tests dynamic registration and browser sign-in with
  [Higgsfield MCP](https://higgsfield.ai/creator-hub/help-center/integrations/what-is-higgsfield-mcp).
  Type tools to refresh the tool list. No tools are invoked. Live registration
  and compatibility with the account's authorization server are unverified.
- **OpenCode / Console** requires a Console key and an exact model ID from the
  [OpenCode catalog](https://opencode.ai/docs/console/models/) supporting the
  OpenAI-compatible chat/completions endpoint. No OpenCode CLI is required.
- **Custom Provider** accepts a trusted OpenAI-compatible Chat Completions base
  URL such as http://127.0.0.1:1234/v1 or a full endpoint, an exact model ID,
  an optional bearer token and a timeout of 5 to 300 seconds. Use HTTPS outside
  loopback. URLs and model IDs are saved in preferences, so keep secrets out of
  both. Use provider selects the destination. The first message tests it and may
  incur charges. Verify the displayed destination before sending any project data.
- **Claude API, Gemini API, OpenAI API** accept a session key or the matching
  ANTHROPIC_API_KEY, GEMINI_API_KEY or OPENAI_API_KEY environment variable.
  API usage may incur charges. Leave the optional model ID empty to load
  available models, or enter an exact ID and click Connect to check that
  model directly. A model is required when sending chat. The panel supplies
  the selected ID. Gemini uses the native generateContent endpoint and accepts
  a bare ID or models/ prefix. GOOGLE_API_KEY is a fallback for GEMINI_API_KEY.
  Connect activates the selected or default choice. Return to Settings to choose another available chat model.
  A listed model may have separate access or endpoint restrictions.
- **Higgsfield API** accepts a key ID and secret joined by a colon and an existing
  request UUID. Enter additional request UUIDs in the panel for job status.
  Generation and importing media remain future work.
- **Ollama and LM Studio** use local servers on ports 11434 and 1234.
  Enter the local model ID and save.

Red errors identify failed steps such as token exchange, model list, model
check or chat. Yellow warnings flag missing input, cancellation or bridge state.
If ChatGPT reports invalid_grant, start a fresh browser sign-in. If Gemini
reports API_KEY_INVALID, check the full key in Google AI Studio. For project
restrictions see [Google's API key guide](https://ai.google.dev/gemini-api/docs/api-key).
Share only the step, HTTP status and reason when reporting an issue.

Direct provider tokens stay in memory. Official runtimes manage their own saved logins. Reconnect after restarting or token expiry.
The host UUID and ChatGPT registration identifiers persist in user preferences.
Disconnect clears the local connection. Manage app access on the provider site.
The old 0.4 Codex profile is unused. Use only trusted plugins on the workstation.
Selection sharing sends names and classes of up to 50 selected nodes with the
recent conversation when enabled. Use a disposable project for testing.

Ask for a chain or enter this command with an existing source node:

```text
/propose {"action":"chain","source":"Constant1","classes":["Grade","Blur","Transform"]}
```

Review before approval. The chain adds up to eight single-input nodes below
the source in one undo group. It leaves existing downstream connections alone.
If execution fails midway, inspect the graph and undo partial changes.

### Optional external MCP clients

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

Checked work denotes implementation. Live provider and Nuke verification is tracked in [WINDOWS-TEST.md](WINDOWS-TEST.md).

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
- [x] Create and configure approved node classes.
- [x] Connect and disconnect nodes.
- [ ] Move, label, group, and organize nodes.
- [ ] Validate graph operations and report results.
- [x] Group edits for undo.
- [ ] Add safe save workflows.

### Phase 4 — MCP Server

- [x] Implement four MCP tools.
- [ ] Implement MCP resources.
- [x] Connect the MCP server to the local Bridge.
- [ ] Test tools with MCP Inspector.
- [x] Review individual operations and chains.
- [ ] Add permission levels.
- [ ] Connect an MCP-compatible AI client.

### Phase 5 — Workflow intelligence

- [x] Convert natural-language requests into explicit operation plans.
- [x] Create reviewed vertical chains from an existing source.
- [ ] Inspect full graph topology before proposing changes.
- [x] Validate plans before execution.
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
