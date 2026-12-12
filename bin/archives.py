"""Verify local plugin packages against the manifest, lock and archive bytes."""
import hashlib
import json
from pathlib import Path
import re
from plugin_zip import inspect

MANIFEST = Path('private/plugins.json')
STORE = Path('private/composer-packages')


def read(path):
    return json.loads(Path(path).read_text())


def check(condition, message):
    if not condition:
        raise ValueError(message)


def packages(config):
    repos = config['repositories']
    if isinstance(repos, dict):
        repos = repos.values()
    for repo in repos:
        if repo.get('type') == 'package':
            package = repo['package']
            if package['type'] == 'wordpress-plugin':
                yield package


def inventory():
    return read(MANIFEST) if MANIFEST.exists() else {}


def verify(root=Path('.')):
    config = read(root / 'composer.json')
    lock = read(root / 'composer.lock')
    entries = read(root / MANIFEST) if (root / MANIFEST).exists() else {}
    expected = set()
    seen = set()
    locked = {p['name']: p for p in lock['packages'] + lock['packages-dev']}
    for package in packages(config):
        name, version = package['name'], package['version']
        entry = entries[name]
        slug = entry['slug']
        check(re.fullmatch('[a-z0-9-]+', slug) and name.split('/')[-1] == slug, 'Invalid slug')
        check(re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}', version), 'Expected a numeric release')
        path = STORE / f'{slug}-{version}.zip'
        check(name not in seen and path not in expected, 'Duplicate package')
        seen.add(name)
        expected.add(path)
        check(package['dist'] == {'type': 'zip', 'url': './' + str(path)}, 'Unexpected archive URL')
        check(config['require'][name] == version, 'Expected exact version')
        for key in ('type', 'version', 'dist'):
            check(package[key] == locked[name][key], 'Lock mismatch for ' + name)
        archive = root / path
        check(archive.resolve() == root.resolve() / path and archive.is_file(), 'Missing or linked archive')
        with archive.open("rb") as stream:
            check(hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"], "Digest mismatch")
        check(inspect(archive, entry)[0] == version, "Plugin header version mismatch")
    check(seen == set(entries), 'Inventory mismatch')
    check(expected == {p.relative_to(root) for p in (root / STORE).glob('*.zip')}, 'Unexpected ZIP')
    for name, package in locked.items():
        url = package.get('dist', {}).get('url', '')
        if package.get('dist', {}).get('type') == 'zip' and not url.startswith('https://'):
            check(name in seen, 'Untracked local ZIP')


if __name__ == '__main__':
    verify()
