"""Choose the content directory once, before installing a new site."""
import argparse
import os
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("name")
name = parser.parse_args().name
os.chdir(Path(__file__).resolve().parent.parent)
if not re.fullmatch(r"[a-z][a-z0-9_-]*", name) or name in {
    "private", "vendor", "wp", "wp-admin", "wp-includes", "wp-json",
}:
    parser.error("Choose a non-reserved lowercase folder name, for example app.")

old = Path("wp-content")
link = Path("public") / old
target = Path(name)
public = Path("public") / name
if any(os.path.lexists(p) for p in (target, public, "vendor", "wp")):
    parser.error("Use a fresh checkout and an unused folder name.")
if (old.is_symlink() or not old.is_dir() or list(old.iterdir()) != [old / ".gitkeep"]
        or not link.is_symlink() or os.readlink(link) != "../wp-content"):
    parser.error("Expected the original empty content directory and public link.")

files = [Path(p) for p in (
    ".gitignore", "composer.json", "wp-config.php", "bin/setup-test-site.sh",
    "tests/archive-install.sh", "tests/smoke.sh",
)]
original = {p: p.read_bytes() for p in files}
if any(b"wp-content" not in data for data in original.values()):
    parser.error("Unexpected template layout.")
lock = Path("composer.lock")
snapshot = lock.read_bytes()
try:
    for path, data in original.items():
        path.write_bytes(data.replace(b"wp-content", name.encode()))
    subprocess.run(["composer", "update", "--lock", "--no-install", "--no-plugins",
                    "--no-scripts", "--no-interaction"], check=True)
    old.rename(target)
    public.symlink_to(Path("..") / target)
    link.unlink()
except (OSError, subprocess.CalledProcessError, KeyboardInterrupt):
    if public.is_symlink():
        public.unlink()
    if not old.exists() and target.is_dir():
        target.rename(old)
    for path, data in original.items():
        path.write_bytes(data)
    lock.write_bytes(snapshot)
    raise
print(f"Review and commit the changes, including {name}/.gitkeep and public/{name}.")
