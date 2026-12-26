# Architecture audit, before implementation

Baseline 736bf1e, 0.7.0. This document describes the incoming checkout.
The local Windows scanner found neither an installation nor a running Nuke.
The user previously demonstrated UI edits on another NukeX 15.1v3 workstation.
Those edits do not establish a client-to-Nuke MCP round trip.

## Inventory and trace

Reviewed the tracked source, tests, build script, plugin entry, manifests,
ignore rules, README and Windows procedure. Searched for authentication,
transport, provider, bridge and startup terms. Compared all ten generated
modules against their source byte for byte. The working ZIP mirrored the
loader, icon and embedded modules. Ignored build output includes an old
archive, scratch text and protocol schemas. No application log files found.

* __main__, scanner, models, platform/{base,windows,linux,macos}, processes,
  planning and reporting form a separate read-only CLI. Filesystem, registry,
  PATH and tasklist/ps results are hints. Substring matching can count helper
  processes. Discovery cannot establish readiness or choose an active bridge.
  The printed plan does not install software.
* pyproject uses setuptools, Python >=3.9, optional mcp>=1.9,<2 and console
  scripts. The SDK needs a newer interpreter than the scanner. The build
  script manually enumerates the embedded modules, copies them to
  plugin/nukemcp_dock and produces NukeMCP.zip. No installer or updater.
  The README reserves rights despite the open-source product description.
* plugin/menu.py adds a temporary import path on GUI startup and guards
  duplicate loads. ui.start registers panel.py before starting the server.
  Failure in chat imports or registration can disable the bridge. The Qt
  timer drains one job per 50 ms on the Nuke thread. No explicit bridge
  close on app exit. QThread objects are retained while running. Cancellation
  is partial, with blocking network reads and no general shutdown coordinator.
* server.py creates FastMCP over stdio. Four functions request status, node
  list, selection or one dictionary edit. No provider login is required.
  No server instructions, resources, prompts, typed edit variants, HTTP,
  integrated client setup, diagnostics or status of prior decisions.
  The scanner prints to stdout separately. Server logging uses SDK defaults.
* bridge.py opens a fresh 127.0.0.1 socket per call. The server is sequential
  despite a bounded queue. One slow peer can delay every client. Five-second
  GUI timeout, seven-second socket timeout. Oversize requests are truncated
  without explicit framing validation. The shared token comes from the
  environment. One port per instance. No explicit readiness probe or peer
  authentication before the client sends its reusable token.
* graph.py shares one global pending review with chat. It validates class,
  static numerical knob, index, movement and chain allowlists, checks for
  stale operands and groups changes for undo. No arbitrary Python tool.
  A chain can partially apply. A single pending proposal blocks others,
  has no identifier, expiry, submitter, or terminal result. No separate
  permissions. No save, deletion, labels, full topology, viewer or Gizmo API.
* Chat and Settings are tabs. Review is a modal confirmation reached from
  toolbar, manual /propose, or model JSON. The chat sends limited selection
  context only when enabled. History is in memory, trimmed for requests,
  and cleared on provider changes. No durable threads, artifact model or
  streaming widget. Responses streaming is collected before display.
* Existing tests cover scanner heuristics, graph mocks, staged edits,
  connection rejection, SDK stdio, simulated agents, loopback callbacks,
  mocked provider requests, an offscreen Qt panel and bundle parity.
  Baseline run in .venv on Python 3.14.4 with MCP 1.30.0 passed 33 tests.
  No verified in-host, real subscription, configuration or concurrency suite.

## Authentication findings

| Path | Actual flow and failure boundary |
| --- | --- |
| Direct ChatGPT | panel selects a saved registration or dynamic client, account.py uses IPv4 loopback state, PKCE, nonce, code exchange, JWKS and RS256 verification via CNG or optional cryptography. Scope gates the catalog and streamed Responses call. Returning registrations are workspace-bound. The reported 3p_login_workspace_scope_denied is an upstream workspace rejection before callback. Earlier single-client reuse could trigger it. The current checkout already has a new-workspace option. No evidence establishes that the Business workspace grants direct plan sharing. The requested offline access yields no implemented refresh. The ID-token audience comparison handles only a scalar. |
| Codex | codex_agent starts the official local app server with a dedicated profile, browser or device flow and ephemeral read-only turns. Requires a runtime on the Nuke machine. Disconnect leaves its saved login. The direct ChatGPT registration is unrelated. |
| Gemini | providers.py uses x-goog-api-key and native generation. Google desktop OAuth in connections.py requires installed client JSON, a project and broad cloud-platform permission. The original HTTP 400 body was discarded by the old code. A Pro plan alone does not establish its cause. Missing project consent, restricted keys or invalid inputs need the actual provider reason to distinguish. No expiry/refresh handling. |
| Antigravity | antigravity.py starts agy acp, checks existing auth, handles oauth-personal and text chunks. Relies on agent-owned quota and settings. Browser copy behavior belonged to a previous Gemini handoff. The current checkout migrates that selection. |
| Claude | API key validates through /v1/models and Messages uses the chosen ID. Browser handoff only copies text. No account OAuth inference or linked billing backend. |
| Higgsfield | Key pair checks an existing job. Separate browser flow dynamically registers an MCP application, exchanges a PKCE code and lists tools. No generation. Hardcoded server routes, session disposal and live compatibility need verification. |
| Local and compatible | Ollama and LM Studio use loopback, OpenCode and Custom use Chat Completions. Selecting an endpoint does not verify credentials. The first message tests it. Account state can misleadingly say connected. |

These are the limits of the evidence. No account access, unredacted error
responses, or provider-side request logs were available. A callback success
page means only that a matching redirect arrived. It cannot prove a valid
token, model entitlement or generation. See [OpenAI workspace binding](https://developers.openai.com/siwc/token-sharing-open-source/sign-in),
[Google OAuth](https://ai.google.dev/gemini-api/docs/oauth),
[Claude Platform OAuth](https://platform.claude.com/docs/en/manage-claude/oauth-apps/overview)
and [Google agent authentication](https://antigravity.google/docs/ide/extensions/acp/).

## Security and reliability priorities

1. Fail closed on malformed requests, unknown fields and unapproved edits.
   Bound work and provide decision IDs, expiry and conflict handling. Treat
   paths and graph data as sensitive. Keep diagnostics free of raw plan,
   token, callback, exception and project text. Tracebacks and the existing
   generic exception paths need review. A local malicious process able to
   impersonate the listener or read the environment is a trust boundary.
2. Keep application secrets out of config backups and stdout. Provider
   secrets currently reside in process memory or environment, except
   external agent profiles. QSettings stores host and registration IDs,
   nonsecret preferences and custom URLs. A URL path could still contain a
   secret. No native credential vault abstraction. Browser callbacks need
   duplicate-parameter and host checks. Clipboard handoff exposes text to
   clipboard managers. Child processes inherit more environment than needed.
3. Catalog filters do not guarantee endpoint support. There is no capability
   registry or reasoning negotiation. Centralize auth method, model metadata,
   account validation, expiry, revocation and reconnect before history.
   Never log access tokens or import another application's saved sessions.

## Recommended sequence

A. Keep embedded code dependency-light. Route all graph actions through one
main-thread dispatcher with explicit review and bounded diagnostic records.
B. Place typed tools, instructions, resources, prompts and lifecycle in the
external SDK package. Use separate client-owned STDIO processes. Keep remote
transport opt-in behind authenticated TLS and independent of the raw bridge.
C. Build client configuration and real handshake diagnostics separately from
chat. Back up and validate changes. Require a live Nuke proof before Stage 3.
D. After the gate, refactor account adapters and native credential storage,
then model/effort controls, SQLite conversation and Gizmo artifact history,
Review navigation and streaming. Separate generation, static checks, sandbox
testing, approved installation and version recovery. Do not execute drafts.
