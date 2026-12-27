# Development and release

Use an external Python 3.11+ virtual environment in a trusted checkout.

    python -m pip install -e ".[server,http]" PySide6-Essentials
    python build_plugin.py
    python -m unittest discover -s tests -v
    python -m nukemcp --verbose

Build before testing. The build copies an explicit list of embedded modules
to plugin/nukemcp_dock and writes the plugin and Windows ZIPs plus a compatibility copy. Edit sources under nukemcp.
Use PySide2 compatibility for Nuke 15. External SDK dependencies do not
belong in the plugin. The server requires loopback for tests. Keep stdout
free for protocol messages. Use temporary config paths and test credentials.

Core tests use SDK clients against simulated graph operations. HTTP tests
use an in-process app and test issuer keys. Provider exchanges use mocks.
Qt runs offscreen. See WINDOWS-TEST.md and docs/MCP_SETUP.md for live checks.

For provider acceptance use a disposable account. Validate a bad key,
a valid key and an expired grant, check masked input, reconnect after restart
with an empty key and vault enabled, disconnect, then verify no generation
until reconnected. Check the vault entry is removed. Test one streamed turn
per provider. Check Auto omits effort, save a draft, tag a Gizmo version,
restart, search, open, duplicate, export and delete it. Inspect Review and
ensure no text executes. Never submit real keys as test fixtures.

## Automation

The GitHub Actions Build NukeMCP workflow builds both packages on Windows, runs tests and uploads the NukeMCP-packages artifact on push, pull request and manual dispatch. Publishing a GitHub release triggers a fresh build and a separate job attaches the tested archives. The release job alone has contents write access. Existing assets of the same name are preserved. Verify the Windows installation and real Nuke behavior before publishing.
