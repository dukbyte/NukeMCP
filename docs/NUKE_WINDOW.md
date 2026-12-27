# Nuke dock

Use the Nodes toolbar NukeMCP icon to open Chat, History, MCP or Settings.
Review edit retains its confirmation dialog. The Review tab previews
pending requests. The dock registers com.nukemcp.Assistant, prefers the
Properties pane and falls back to the available host pane. Navigation
reuses an existing widget. Nuke manages layout storage. When the host
destroys a widget, reopen saved conversations from History.

Manual host checklist for each supported Nuke, NukeX and Studio build

1. Back up user startup files. Load one plugin copy. Restart twice. Verify
   one toolbar menu and the same five tabs. Inspect Script Editor on errors.
2. Open Chat, complete a turn, open History via toolbar and via tab. Confirm
   identical items. Type an unsent draft, switch tabs and check it survives.
3. Float the panel, hide it, reopen History. Close and reopen it docked.
   Check no duplicate panel or menu. Save and restore a Nuke layout.
4. Compare the MCP header to the installed host, Python, Qt and OS.
   Start, retest, restart and stop the diagnostic server. Try an invalid
   server path, then recover. Quit during a diagnostic check.
5. Test agent inspection and rejection as described in MCP_SETUP.md.
   Verify provider login is unnecessary throughout.
