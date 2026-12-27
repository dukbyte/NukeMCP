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

**Build NukeMCP** builds and tests both ZIPs on Windows. Branch pushes, pull requests and manual runs upload the **NukeMCP-packages** artifact under Actions. To publish a GitHub Release, verify the Windows installation and real Nuke behavior, commit and push the changes including the workflow, then tag that exact commit. Use an unused `vX.Y.Z` matching `nukemcp.__version__`. For example, for 0.9.0 run

```powershell
git fetch origin --tags
git tag -a v0.9.0 -m "NukeMCP 0.9.0"
git push origin v0.9.0
```

The tag push runs the tests and creates a release with generated notes, **NukeMCP-Windows.zip** and **NukeMCP.zip**. Check **Actions > Build NukeMCP > publish** and **Releases**. Only the publish job requests contents write access. A mismatched numeric version fails the build. Never move an existing release tag. For a new release update the package version first. Publishing a release manually still triggers a build that adds missing ZIPs where GitHub allows uploads. Reruns preserve existing assets.
