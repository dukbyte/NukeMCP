# Runtime boundaries

The scanner (python -m nukemcp --verbose) reports installations and process
hints. Select a live session by Bridge port and confirm the returned PID.
The plugin's menu.py loads bootstrap before chat. It starts loopback RPC
and a Qt timer that dispatches queued requests on Nuke's GUI thread.
Shutdown stops the timer and listener. Embedded modules need Nuke and its
PySide version. Keep SDK, server and client configuration dependencies
in a separate interpreter.

Each local agent runs a FastMCP child over stdio. The optional remote path
uses the same tool catalog with read-only policy. Strict argument models
and tool permissions precede authenticated RPC. Each request reconnects.
Operations and graph perform host-side checks. Review owns one queue per
host with at most 16 pending requests, including multiple from one client. The graph_apply_edits tool validates a batch before starting one Undo group. Session auto-accept can return an applied receipt immediately for routine edits when the queue is empty. Receipts expire.
Resources nuke://session/status and nuke://graph/nodes plus the
inspect_composition prompt provide read workflows. nuke_get_logs returns
bounded operation metadata. It does not read arbitrary application files.

Chat uses provider workers and shares inspection and graph review with
the Bridge. Local manual actions are controlled by the user. No arbitrary
Python or generated Gizmo execution is exposed. Setup runs the external
helper via QProcess. SQLite stores local conversation snapshots and Gizmo
references. Review shows assistant text and the next request. Modal approval
rechecks that request before mutation.

The supplied 0.8 workstation probe reached Nuke 15.1v3 through an SDK client
with protocol 2025-11-25, 19 read tools and one listed node. This evidence
predates the 0.9 UI and keychain changes. Named hosts remain to be verified.
