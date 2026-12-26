# Windows acceptance checklist for NukeMCP 0.4

Use a disposable script, one instance at a time. Repeat in Nuke 15.1v3
and 17.0v3. Record version, Python version, test result and any Script
Editor traceback. Remove tokens, keys and project details before sharing.

## ChatGPT on the separate Nuke workstation

- [ ] Verify codex --version in a new terminal. Restart Nuke.
- [ ] Connect with Browser, save with a blank model, and ask a Nuke question.
- [ ] In Settings check the last request token count and Refresh usage.
- [ ] Ask for a Blur node. Reject the first suggested edit and verify no change.
- [ ] Ask again, approve, then undo. Enable selection sharing only for test data.
- [ ] Restart Nuke, refresh account status and sign out.
- [ ] If your account supports it, reconnect using Device code.
- [ ] Confirm external guides never replace the active chat provider.
- [ ] Omit codes, login URLs, tokens and account details from screenshots.

## Startup

- [ ] Install the standalone ZIP per README. Confirm Window > Custom > NukeMCP
      opens the same dock as the Nodes toolbar and Settings shows NukeMCP 0.4.0.
      Skip the temporary NUKE_PATH step when using the ZIP.

- [ ] Follow the README PowerShell launch. Confirm the scanner lists both
      Nuke executables and excludes nukeCrashFeedback.exe.
- [ ] Verify existing menus and plugins still work and the teal NukeMCP icon appears once
      in the left Nodes toolbar. Verify the former top-level menu is gone.
- [ ] Choose Chat. Check docking next to Properties. Choose Settings from
      the toolbar. Verify the existing panel switches tabs without duplicates.
- [ ] Enter a provider and model ID. Save, close and reopen the panel.
      Verify the model is retained across a Nuke restart.
- [ ] Switch providers. Check separate model lists, key availability and
      selection sharing. Clear the model ID and save for commands only.
- [ ] Save and restore a workspace containing NukeMCP.
- [ ] If test_stdio skips, install the server extra in the same virtual
      environment per README. The optional panel test uses PySide6-Essentials
      in that external test environment. Nuke uses its own bundled Qt.
- [ ] Open NukeMCP > Chat. Check /status against the actual version.
- [ ] Create Read1 or Constant1 and select it. Compare /nodes and /selection.
- [ ] Check /clear, closing and reopening chat, and typing a message without a model.
- [ ] With NUKEMCP_TOKEN unset, restart. Verify the offline warning and local commands.
- [ ] Restore the token and restart. Verify the listening address is 127.0.0.1.
- [ ] If using permanent loading, verify a terminal-mode launch has no chat or listener.

## Graph edits without an AI account

Enter these one at a time into Chat. Accept only the expected operations.
Use the actual node names if Nuke chooses different ones.

- [ ] Reject the first proposal. Confirm the graph remains unchanged.
- [ ] Repeat and approve. Confirm one disconnected Blur appears.
- [ ] Apply size 12 and verify in Properties. Undo once, verify, then redo.
- [ ] Verify position and connection changes, then disconnect.
- [ ] Verify an unsupported class and an animated size are refused.

```text
/propose {"action":"create","target":"Blur"}
/propose {"action":"set","target":"Blur1","knob":"size","value":12}
/propose {"action":"move","target":"Blur1","x":200,"y":300}
/propose {"action":"connect","target":"Blur1","index":0,"source":"Constant1"}
/propose {"action":"disconnect","target":"Blur1","index":0}
/propose {"action":"create","target":"Write"}
```

## MCP and chat

- [ ] In Codex or Claude Code list tools and confirm four Nuke tools appear.
- [ ] Ask for selected node names and compare with /selection.
- [ ] Ask for a Blur size change. Verify nothing changes until NukeMCP > Review edit.
- [ ] Change size manually before approval and verify the stale proposal fails.
- [ ] Request again, approve, and verify Undo works.
- [ ] Run the client with a different token and confirm authentication fails.
- [ ] For each configured provider, check the displayed destination before sending
      a non-sensitive test question. Confirm Nuke stays responsive during reply.
- [ ] Close Nuke and verify the MCP tools can no longer inspect the session.
- [ ] Revert the loader or close the temporary shell and verify clean startup.

