"""Fail closed if there is no uniquely identifiable viewer surface."""


def capture():
    import base64
    try:
        from PySide6 import QtCore, QtWidgets
    except ImportError:
        from PySide2 import QtCore, QtWidgets
    surfaces = [w for w in QtWidgets.QApplication.allWidgets()
                if w.isVisible() and "viewer" in w.metaObject().className().lower()
                and (hasattr(w, "grabFramebuffer") or hasattr(w, "grabFrameBuffer"))]
    if len(surfaces) != 1:
        raise ValueError("Cannot identify a unique visible Viewer framebuffer")
    widget = surfaces[0]
    grab = getattr(widget, "grabFramebuffer", None) or widget.grabFrameBuffer
    image = grab()
    if image.isNull():
        raise ValueError("Viewer returned an empty image")
    image = image.scaled(800, 450, QtCore.Qt.KeepAspectRatio)
    from importlib import import_module
    gui = import_module(QtCore.__name__.split(".")[0] + ".QtGui")
    confirm = QtWidgets.QMessageBox()
    confirm.setWindowTitle("NukeMCP")
    confirm.setText("Share this exact preview with the requesting MCP client?")
    confirm.setIconPixmap(gui.QPixmap.fromImage(image))
    confirm.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
    confirm.setDefaultButton(QtWidgets.QMessageBox.No)
    if confirm.exec_() != QtWidgets.QMessageBox.Yes:
        raise ValueError("Preview declined")
    buf = QtCore.QBuffer()
    buf.open(QtCore.QIODevice.WriteOnly)
    if not image.save(buf, "JPEG", 80):
        raise ValueError("JPEG preview is unavailable")
    return {"mimeType": "image/jpeg", "data": base64.b64encode(bytes(buf.data())).decode("ascii")}
