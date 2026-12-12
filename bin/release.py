"""Create a trusted inventory at build time, then compare from outside PHP."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root):
    files = {}
    def fail(error):
        raise error
    for current, dirs, names in os.walk(root, onerror=fail):
        for name in dirs[:] + names:
            path = Path(current, name)
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                if not path.resolve(strict=True).is_relative_to(root):
                    raise ValueError('External link: ' + relative)
                files[relative] = 'link:' + os.readlink(path)
            elif path.is_dir():
                if relative in ('.git', 'private', 'tests'):
                    dirs.remove(name)
            elif not path.is_file():
                raise ValueError('Unexpected special file')
            elif relative.startswith(('wp-content/uploads/', 'wp-content/cache/')) and not (
                re.search(r'\.(php\d*|phtml|phar|cgi|sh|js)(\.|$)', name, re.I)
                or name.startswith('.') or os.access(path, os.X_OK)
            ):
                continue
            else:
                files[relative] = digest(path)
    return files


def compare(expected, actual):
    return {kind: sorted(paths) for kind, paths in {
        'added': actual.keys() - expected.keys(), 'missing': expected.keys() - actual.keys(),
        'modified': {k for k in actual.keys() & expected.keys() if actual[k] != expected[k]}
    }.items()}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def build(root):
    def git(*args):
        return subprocess.check_output(['git', '-C', root, *args], text=True).strip()
    if git('status', '--porcelain'):
        raise ValueError('Use a clean checkout')
    installed = json.loads((root/'vendor/composer/installed.json').read_text())
    lock = json.loads((root/'composer.lock').read_text())
    if installed['dev'] or {p['name']:p['version'] for p in installed['packages']} != {
            p['name']:p['version'] for p in lock['packages']}:
        raise ValueError('Production dependencies do not match lock')
    return dict(commit=git('rev-parse','HEAD'), built=now(), lock=digest(root/'composer.lock'),
                plugins={p['name']:p['version'] for p in lock['packages']
                         if p['type'] in ('wordpress-plugin','wordpress-muplugin')},
                files=inventory(root))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['build','check'])
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.manifest.resolve().is_relative_to(root):
        parser.error('Store the authoritative manifest outside the release')
    if args.action == 'build':
        report = build(root)
        with args.manifest.open('x') as stream:
            json.dump(report, stream, sort_keys=True)
    else:
        report = json.loads(args.manifest.read_text())
        changes = compare(report['files'], inventory(root))
        print(json.dumps(dict(commit=report['commit'], checked=now(), changes=changes)))
        raise SystemExit(any(changes.values()))
