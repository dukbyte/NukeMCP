# Windows acceptance checklist for NukeMCP 0.7

Use a disposable script, one instance at a time. Repeat in Nuke 15.1v3
and 17.0v3. Record version, Python version, test result and any Script
Editor traceback. Remove tokens, keys and project details before sharing.

## AI on the separate Nuke workstation

- [ ] Start Nuke without installing any provider CLI. Open Settings from the left toolbar.
- [ ] Confirm account choices come first and Custom Provider is last.
- [ ] Click Return to Nuke on the browser callback page and verify Nuke activates or flashes.
- [ ] Test Claude browser handoff using non-sensitive text. Check Import reply.
- [ ] ChatGPT direct login shows Add account or workspace and retains any previous registration.
- [ ] If using Codex, test Business sign-in, a new question and a follow-up in Nuke.
- [ ] With Antigravity installed, connect and sign in once. Verify Send stays in Nuke
      and a follow-up does not open the Gemini website. Test rejection of a proposed edit.
- [ ] If a desktop Google OAuth client is available, verify model selection and one reply.
- [ ] Test Higgsfield account login and tool listing. No job should start.
- [ ] Test OpenCode with an OpenAI-compatible model and a dedicated key.
- [ ] Try Custom Provider with a trusted local server. Check URL, model and timeout.
- [ ] Confirm remote plain HTTP URLs are rejected and keys disappear on restart.
- [ ] Verify ChatGPT opens the browser with no manual model field. If invalid_grant appears, retry once.
- [ ] Verify missing credentials give a yellow warning and a rejected request gives a red error.
- [ ] For Gemini, Claude and OpenAI APIs try discovery with blank ID, then check a specific ID.
- [ ] Send a follow-up to Gemini and verify it retains conversational context.
- [ ] Cancel once. Retry and authorize. Record any visible errors without secrets.
- [ ] Send a question and verify last-response tokens and the ChatGPT usage link.
- [ ] Test an incorrect API key and verify an inline error. Test authorized API providers.
- [ ] Check model selection after connecting. Disconnect, restart and verify no stored key.
- [ ] For Higgsfield check an existing request ID without generating new media.
- [ ] Ask for a Grade and Blur below Constant1. Reject first, then approve and undo.
- [ ] Never share login URLs, keys, access tokens or private project names.

## Startup

- [ ] Install the standalone ZIP per README. Check that Window > Custom has no added
      NukeMCP command and Settings shows NukeMCP 0.7.0.
      Skip the temporary NUKE_PATH step when using the ZIP.

- [ ] Follow the README PowerShell launch. Confirm the scanner lists both
      Nuke executables and excludes nukeCrashFeedback.exe.
- [ ] Verify existing menus and plugins still work and the teal NukeMCP icon appears once
      in the left Nodes toolbar. Verify the former top-level menu is gone.
- [ ] Choose Chat. Check docking next to Properties. Choose Settings from
      the toolbar. Verify the existing panel switches tabs without duplicates.
- [ ] Choose a local provider and enter a model ID. Save, close and reopen the panel.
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
- [ ] With NUKEMCP_TOKEN unset, restart. Verify the neutral external-client status and local commands.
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
/propose {"action":"chain","source":"Constant1","classes":["Grade","Blur"]}
/propose {"action":"create","target":"Write"}
```

## Optional external MCP and chat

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

