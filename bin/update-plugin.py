"""Stage and verify a single vendor release before replacing any tracked file."""
import argparse
import datetime
import hashlib
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

from archives import MANIFEST, STORE, check, inventory, packages, read, verify
from urgent import environment
from plugin_zip import inspect, compare


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def update(name, source, released):
    verify()
    config = read('composer.json')
    entries = inventory()
    entry = entries[name]
    package = next(p for p in packages(config) if p['name'] == name)
    old = Path(package['dist']['url'])
    previous, before = inspect(old, entry)
    version, after = inspect(source, entry)
    check(tuple(map(int, version.split('.'))) > tuple(map(int, previous.split('.'))),
          'Require a newer release. Investigate republished archives separately.')
    new = STORE / f"{entry['slug']}-{version}.zip"
    if released:
        stamp = datetime.datetime.fromisoformat(released)
        check(stamp.tzinfo and stamp <= datetime.datetime.now(datetime.timezone.utc), 'Invalid release time')
        package['time'] = released
    else:
        package.pop('time', None)
    package['version'] = config['require'][name] = version
    package['dist']['url'] = './' + str(new)
    with tempfile.TemporaryDirectory(dir='.') as directory:
        root = Path(directory)
        shutil.copytree('private', root / 'private')
        shutil.copytree('packages', root / 'packages')
        shutil.copy('composer.lock', root)
        (root / old).unlink()
        shutil.copyfile(source, root / new)
        with (root / new).open('rb') as stream:
            entry['sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        write(root / MANIFEST, entries)
        write(root / 'composer.json', config)
        with environment() as env:
            subprocess.run(['composer', 'update', name, '--no-plugins', '--no-scripts',
                        '--no-install', '--no-interaction'], check=True, cwd=root, env=env)
        verify(root)
        def others(path):
            lock = read(path)
            return [p for k in ('packages', 'packages-dev') for p in lock[k] if p['name'] != name]
        check(others('composer.lock') == others(root / 'composer.lock'), 'Unrelated lock changes')
        targets = [Path('composer.json'), Path('composer.lock'), MANIFEST]
        backup = {p: p.read_bytes() for p in targets}
        try:
            (root / new).replace(new)
            for path in targets:
                (root / path).replace(path)
            old.unlink()
        except BaseException:
            for path, data in backup.items():
                path.write_bytes(data)
            new.unlink(missing_ok=True)
            raise
    print(f'{name} {previous} → {version}. Added, removed, modified:', compare(before, after))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('zip', type=Path)
    parser.add_argument('--released', help='Verified ISO 8601 timestamp with timezone')
    args = parser.parse_args()
    update(args.name, args.zip, args.released)
