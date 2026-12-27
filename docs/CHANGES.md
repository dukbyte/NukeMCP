# File guide from baseline 736bf1e through 0.9

## Host and server

* nukemcp/__init__.py and pyproject.toml version the package, SDK and extras.
* plugin/menu.py loads the independent bootstrap. nukemcp/bootstrap.py owns
  GUI dispatch and shutdown. nukemcp/bridge.py authenticates bounded RPC.
* nukemcp/operations.py handles reads and audit metadata. nukemcp/graph.py
  validates and queues edits. nukemcp/capture.py gates viewer screenshots.
* nukemcp/server.py serves MCP. nukemcp/tools.py defines strict schemas.
  nukemcp/http_transport.py configures remote authentication and transport.
* nukemcp/probe.py and Test-NukeMCP.ps1 run the isolated live read check.
* nukemcp/integrations.py handles detection, validated edits, diagnostics
  and rollback. nukemcp/setup_panel.py runs it from Settings.
* nukemcp/vault.py implements OS credential access for API and Bridge keys.

## Optional interface

* nukemcp/account.py checks OAuth callbacks, identity and streamed Responses.
  nukemcp/connections.py handles Google offline grants. nukemcp/session.py
  manages expiry and serialized rotation.
* nukemcp/providers.py adds auth methods, model metadata, checked effort
  and stream parsing. nukemcp/panel.py wires Settings, tabs and credentials.
  nukemcp/ui.py dispatches replies, previews and conversation events.
* nukemcp/workspace.py provides selectors, history actions and review.
  nukemcp/history.py stores sanitized SQLite records.
* build_plugin.py packages the plugin and Windows workstation kit.
  Changed plugin/nukemcp_dock copies of __init__, account, bootstrap, bridge,
  capture, connections, graph, history, operations, panel, providers, session,
  setup_panel, ui, vault and workspace mirror their namesakes. NukeMCP.zip
  is the standalone build. NukeMCP-Windows-Test.zip includes server source.

## Checks and documentation

* tests/test_core.py exercises clients and reconnect. tests/test_http.py
  checks JWT and transport policy. tests/test_plugin.py checks RPC and stdio.
* tests/test_integrations.py checks client files. tests/test_panel.py checks
  the packaged Qt dock. tests/test_account.py checks sign-in.
  tests/test_workspace.py covers callback rejection, refresh, catalogs,
  streaming, credential routing and history.
* README.md covers installation. WINDOWS-TEST.md covers isolated probing.
  docs/ARCHITECTURE_AUDIT.md records the baseline. docs/ARCHITECTURE.md
  covers runtime layers. docs/MCP_SETUP.md covers agents and remote setup.
  docs/AI_PROVIDERS.md and docs/AUTHENTICATION.md describe chat and grants.
  docs/SECURITY.md documents trust boundaries. docs/DEVELOPMENT.md describes
  checks. docs/ROADMAP.md records remaining work. This file indexes changes.
