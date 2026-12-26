# Windows acceptance checklist for NukeMCP 0.3

Use a disposable script, one instance at a time. Repeat in Nuke 15.1v3
and 17.0v3. Record version, Python version, test result and any Script
Editor traceback. Remove tokens, keys and project details before sharing.

## Startup

- [ ] Follow the README PowerShell launch. Confirm the scanner lists both
      Nuke executables and excludes nukeCrashFeedback.exe.
- [ ] Verify existing menus and plugins still work and NukeMCP appears once.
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

