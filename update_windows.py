"""Update an existing standalone installation. Run with Nuke and agents closed."""
import argparse
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def update(source, target):
    target = target.resolve()
    if target.name.lower() == ".nuke" or not (target / "nukemcp_dock/panel.py").is_file():
        raise SystemExit("Select the actual plugin folder containing nukemcp_dock/panel.py.")
    if "_start_nukemcp_dock" not in (target / "menu.py").read_text(encoding="utf-8"):
        raise SystemExit("Unrecognized menu.py. No plugin files changed.")
    if source.resolve() == target:
        raise SystemExit("Extract this kit separately from the installed plugin.")
    files = [source / "menu.py", source / "NukeMCP.png",
             source / "nukemcp_dock/agent_prompt.json", *sorted((source / "nukemcp_dock").glob("*.py"))]
    if not all(p.is_file() for p in files) or not (source / "nukemcp_dock/setup_panel.py").is_file():
        raise SystemExit("Incomplete update kit.")
    backup = Path.home() / ".nukemcp/backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if target in backup.parents:
        raise SystemExit("Choose a plugin folder outside the backup path.")
    shutil.copytree(target, backup, symlinks=True)
    print("Plugin backup:", backup)
    if (target / "nukemcp_dock").resolve().parent != target:
        raise SystemExit("Linked plugin package. Update its real location.")
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        for index, path in enumerate(files):
            staged = Path(tmp) / str(index)
            shutil.copyfile(path, staged)
            staged.replace(target / path.relative_to(source))
    print("Updated plugin:", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", type=Path, default=Path.home() / ".nuke/NukeMCP")
    parser.add_argument("--server", type=Path, default=Path.home() / ".nukemcp/server/Scripts/python.exe")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if not args.server.is_file():
        sys.exit("Choose the existing external Python using --server.")
    update(root / "plugin", args.plugin)
    subprocess.run([str(args.server.resolve()), "-m", "pip", "install", "--no-deps", "--force-reinstall", "."],
                   cwd=root, check=True)
    print("Restart Nuke and Codex. Look for Artist tools r3 in the MCP tab.")
