"""GUI bootstrap for the standalone NukeMCP distribution."""
import os
import sys
import traceback

import nuke


def _start_nukemcp_dock(directory):
    if getattr(nuke, "_nukemcp_dock_path", None):
        nuke.tprint("NukeMCP duplicate ignored. Active path: " + nuke._nukemcp_dock_path)
        return
    sys.path.insert(0, directory)
    try:
        from nukemcp_dock import __version__, bootstrap
        bridge_status = bootstrap.start(nuke)
        from nukemcp_dock import ui
        ui.start(bridge_status)
        nuke._nukemcp_dock_path = directory
        nuke.tprint("NukeMCP " + __version__ + " loaded from " + ui.__file__)
    finally:
        sys.path.remove(directory)


if nuke.GUI:
    try:
        _start_nukemcp_dock(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        nuke.tprint("NukeMCP startup or toolbar registration failed. Check the Script Editor traceback.")
        traceback.print_exc()
