# Contributing to NukeMCP

Start with a small reproducible example and explain the artist's workflow. For large changes, discuss scope in an issue first. Follow the [development guide](docs/DEVELOPMENT.md) to set up a virtual environment.

1. Edit sources in nukemcp. The copies in plugin/nukemcp_dock are generated.
2. Keep provider login independent from external MCP. Keep Nuke calls on the GUI thread. Only approved, validated actions may change the graph or create files.
3. Add tests for the working path and likely failures. Test narrow docks as well as wide windows.
4. Run the build and test commands below from the repository root.

    python build_plugin.py
    python -m unittest discover -s tests -v
    git diff --check

5. Include updated generated plugin files and relevant docs. Do not commit credentials, config backups, local reports or production scripts. Describe any new dependencies and permissions.
6. In your pull request explain what changed, how to verify it, what you tested in a real Nuke session and which environments you could not test. Use example comps or sanitized screenshots.

Do not post credentials or security-sensitive details in public issues. Contact the maintainers privately about security concerns.
