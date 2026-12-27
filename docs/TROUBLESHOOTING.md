# Connection troubleshooting

| Symptom | Likely cause and recovery |
| --- | --- |
| History missing | Old loader or duplicate plugin. Check the startup path in Script Editor, load one updated copy and restart. |
| Not installed or failed handshake | Select the external venv Python and reinstall .[server] from the checkout. Retry Start Server. |
| Agent not detected | GUI PATH may differ from the shell. Check the client executable and View Configuration. |
| Configuration invalid | Inspect the named file locally for syntax issues or duplicate keys. Preserve other entries. Retry after correction. |
| Installed but absent in agent | Check scope, restart the client and allow discovery to finish. Repeat the agent listing command. |
| Authentication required | Enable vault under the same OS user or match the environment token and port. Restart both processes. |
| Tools visible but Bridge unavailable | Start GUI Nuke with the plugin and an open comp. Verify port and PID. Retry Test Connection. |
| No live graph | A handshake can succeed without Nuke. Confirm readiness with node_list before requesting edits. |

Copy diagnostics shares the latest diagnostic session summary. Avoid sending
raw config files, provider errors with secrets, or client logs.
