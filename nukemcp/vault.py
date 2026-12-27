"""User-scoped OS credentials. No plaintext fallback."""
import ctypes
import os
import sys
from ctypes import wintypes as wt


class Credential(ctypes.Structure):
    _fields_ = [("flags", wt.DWORD), ("kind", wt.DWORD), ("target", wt.LPWSTR),
                ("comment", wt.LPWSTR), ("modified", wt.FILETIME),
                ("size", wt.DWORD), ("blob", ctypes.c_void_p), ("persist", wt.DWORD),
                ("count", wt.DWORD), ("attrs", ctypes.c_void_p), ("alias", wt.LPWSTR),
                ("user", wt.LPWSTR)]


def _windows(name, action, value):
    api = ctypes.WinDLL("Advapi32", use_last_error=True)
    if action == "save":
        raw = value.encode()
        if len(raw) > 2560:
            raise RuntimeError("Credential exceeds Windows vault capacity.")
        data = ctypes.create_string_buffer(raw)
        item = Credential(kind=1, target=name, size=len(raw), blob=ctypes.addressof(data),
                          persist=2, user="NukeMCP")
        if api.CredWriteW(ctypes.byref(item), 0):
            return
    elif action == "delete":
        if api.CredDeleteW(name, 1, 0):
            return
    else:
        pointer = ctypes.POINTER(Credential)()
        if api.CredReadW(name, 1, 0, ctypes.byref(pointer)):
            try:
                return ctypes.string_at(pointer.contents.blob, pointer.contents.size).decode()
            finally:
                api.CredFree(pointer)
    if ctypes.get_last_error() != 1168:
        raise RuntimeError("Windows Credential Manager unavailable.")


def credential(slot, action="read", value=None):
    if action not in ("read", "save", "delete"):
        raise ValueError("Unsupported vault operation")
    if os.name == "nt":
        return _windows("NukeMCP/" + slot, action, value)
    try:
        if sys.platform == "darwin":
            from keyring.backends.macOS import Keyring
        else:
            from keyring.backends.SecretService import Keyring
        backend = Keyring()
        if action == "save":
            return backend.set_password("NukeMCP", slot, value)
        stored = backend.get_password("NukeMCP", slot)
        if action == "read":
            return stored
        if stored is not None:
            backend.delete_password("NukeMCP", slot)
    except Exception:
        raise RuntimeError("OS keychain unavailable. Use session credentials.") from None


def bridge_token(port, create=False):
    import secrets
    slot = "bridge-" + str(port)
    try:
        value = credential(slot)
        if not value and create:
            value = secrets.token_hex(32)
            credential(slot, "save", value)
        return value or ""
    except RuntimeError:
        if create:
            raise
        return ""

