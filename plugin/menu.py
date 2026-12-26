import os
import sys
import traceback

import nuke

if nuke.GUI:
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from nukemcp import ui
        ui.start()
    except Exception:
        traceback.print_exc()
