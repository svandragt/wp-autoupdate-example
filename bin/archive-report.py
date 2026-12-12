"""Report aggregate file changes against the PR base without printing vendor code."""
import json
from pathlib import Path
import subprocess
import tempfile
from archives import MANIFEST, read, inventory, packages, check, verify
from plugin_zip import inspect, compare


def base(path):
    return subprocess.check_output(['git', 'show', 'HEAD^1:' + str(path)])


verify()
old = {p['name']: p for p in packages(json.loads(base('composer.json')))}
previous = json.loads(base(MANIFEST)) if old else {}
for package in packages(read('composer.json')):
    name = package['name']
    entry = inventory()[name]
    version, after = inspect(Path(package['dist']['url']), entry)
    before = {}
    prior = 'new'
    if name in old:
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'previous.zip'
            archive.write_bytes(base(Path(old[name]['dist']['url'])))
            prior, before = inspect(archive, previous[name])
        if entry['sha256'] == previous[name]['sha256']:
            continue
        check(tuple(map(int, version.split('.'))) > tuple(map(int, prior.split('.'))),
              'Replaced or downgraded release')
    added, removed, changed = compare(before, after)
    print(f"### {name} {prior} → {version}\n\nSHA-256 `{entry['sha256']}`\n")
    print(f'{added} added, {removed} removed, {changed} modified. Verify vendor provenance before merge.')
for name in old.keys() - inventory().keys():
    print('Removed', name)
