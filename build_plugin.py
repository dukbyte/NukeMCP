"""Refresh the standalone plugin folder and Windows-friendly distribution."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugin"
MODULES = ("__init__", "ui", "panel", "providers", "bridge", "vault", "session", "history", "workspace", "setup_panel", "bootstrap", "operations", "capture", "graph", "account", "connections", "antigravity", "codex_agent")


def build():
    package = PLUGIN / "nukemcp_dock"
    package.mkdir(exist_ok=True)
    files = [PLUGIN / "menu.py", PLUGIN / "NukeMCP.png"]
    for module in MODULES:
        source = ROOT / "nukemcp" / (module + ".py")
        target = package / source.name
        target.write_bytes(source.read_bytes())
        files.append(target)
    with ZipFile(ROOT / "NukeMCP.zip", "w", ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, "NukeMCP/" + path.relative_to(PLUGIN).as_posix())


    sources = [ROOT / name for name in ("update_windows.py", "Test-NukeMCP.ps1", "README.md", "WINDOWS-TEST.md", "pyproject.toml")]
    sources += list((ROOT / "nukemcp").rglob("*.py")) + list((ROOT / "docs").glob("*.md"))
    with ZipFile(ROOT / "NukeMCP-Windows-Test.zip", "w", ZIP_DEFLATED) as archive:
        for path in sorted(files + sources):
            archive.write(path, path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    build()
