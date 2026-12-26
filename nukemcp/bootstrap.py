"""Start the bridge before importing optional provider code."""
from .bridge import Bridge, settings


def start(nuke):
    try:
        from PySide6 import QtCore
    except ImportError:
        from PySide2 import QtCore
    if getattr(nuke, "_nukemcp_runtime", None):
        return nuke._nukemcp_runtime[2]
    try:
        bridge = Bridge(*settings())
    except (ValueError, OSError) as exc:
        return "Bridge offline: " + str(exc)
    timer = QtCore.QTimer()
    timer.timeout.connect(lambda: bridge.dispatch(nuke))
    timer.start(50)
    status = "Bridge listening on 127.0.0.1:" + str(bridge.server_address[1])
    nuke._nukemcp_runtime = (bridge, timer, status)

    def stop():
        timer.stop()
        bridge.close()
        nuke._nukemcp_runtime = None

    QtCore.QCoreApplication.instance().aboutToQuit.connect(stop)
    return status
