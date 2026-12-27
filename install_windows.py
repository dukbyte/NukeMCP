"""Install the plugin and local server under the current Windows account."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import venv

from update_windows import update


def install(root, home):
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11 or newer for the external server.")
    target = home / ".nuke/NukeMCP"
    env = home / ".nukemcp/server"
    python = env / "Scripts/python.exe"
    if not python.is_file():
        venv.create(env, with_pip=True)
    subprocess.run([str(python), "-m", "pip", "install", ".[server]"], cwd=root, check=True)
    if target.exists():
        update(root / "plugin", target)
    else:
        shutil.copytree(root / "plugin", target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    print("Plugin:", target)
    print("Server:", python)
    print('If you have no existing loader, add these two lines once to', target.parent / "init.py")
    print('import nuke\nnuke.pluginAddPath("./NukeMCP")')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    if sys.platform != "win32":
        sys.exit("See README.md for the manual macOS and Linux setup.")
    install(Path(__file__).resolve().parent, Path.home())
