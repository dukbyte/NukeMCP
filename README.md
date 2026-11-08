# NukeMCP

**An MCP-powered AI integration for Foundry Nuke, NukeX, and Nuke Studio.**

NukeMCP aims to let an AI assistant inspect and operate Nuke through a carefully controlled bridge, starting with node-graph workflows and growing toward timeline operations, 3D workflows, and developer tooling for Gizmos and plugins.

> **Current status: `v0.1.0` — Environment Discovery Prototype**
>
> This repository currently contains a read-only cross-platform environment scanner. The MCP server, in-Nuke bridge, and node-graph control are planned next milestones; they are not implemented in this prototype yet.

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

Nuke provides its own embedded Python environment and runtime modules. The `nuke` module should not be imported into an unrelated system Python process. NukeMCP therefore plans to load a small Bridge inside Nuke (using its startup/plugin mechanism) and communicate with it from a separate MCP server.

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

Nuke itself is not required to run the scanner. A Nuke installation is needed for future Bridge integration and testing.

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

## Important Nuke startup-script safety

Nuke commonly uses `init.py` and `menu.py` startup scripts in plugin paths, including the user's `.nuke` directory.

When Bridge installation is implemented, NukeMCP must:

1. Detect existing `init.py` and `menu.py` files.
2. Back them up before making any change.
3. Add a small managed loader entry rather than replacing the files.
4. Make installation and uninstallation reversible.
5. Never silently overwrite a user's custom scripts.

The current prototype does not perform any of these changes.

## Project structure

```text
NukeMCP/
├── nukemcp/
│   ├── __main__.py
│   ├── models.py
│   ├── processes.py
│   ├── planning.py
│   ├── reporting.py
│   ├── scanner.py
│   └── platform/
│       ├── base.py
│       ├── windows.py
│       ├── linux.py
│       └── macos.py
├── tests/
│   └── test_scanner_helpers.py
├── .gitignore
├── pyproject.toml
└── README.md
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

- [ ] Bootstrap loaded from Nuke's plugin/startup path.
- [ ] Detect Nuke version, runtime, and application mode.
- [ ] Authenticated local communication endpoint.
- [ ] Command queue and structured request/response messages.
- [ ] Main-thread dispatcher for Nuke API and UI operations.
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
- [ ] Connect the MCP server to the local Bridge.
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
