"""Changes outside the routine update policy require human review."""
import json
import re
import subprocess
from urllib.parse import urlsplit
from pathlib import Path


def packages(lock):
    return {p['name']: p for p in lock['packages'] + lock['packages-dev']}


def reasons(old, new):
    for name in old.keys() | new.keys():
        if name not in old or name not in new:
            yield name + ': package added or removed'
            continue
        a, b = old[name], new[name]
        if {key: value for key, value in a.items() if key != 'published-time'} == {
                key: value for key, value in b.items() if key != 'published-time'}:
            continue
        if a['type'] == 'composer-plugin' or a['type'] != b['type']:
            yield name + ': installer or type changed'
        versions = [p['version'].lstrip('v') for p in (a, b)]
        if not all(re.fullmatch(r'\d+(?:\.\d+){1,3}', v) for v in versions):
            yield name + ': nonstandard version'
        else:
            x, y = [tuple(map(int, v.split('.'))) for v in versions]
            if y <= x or x[0] != y[0]:
                yield name + ': downgrade, major or same-version change'
        urls = [urlsplit(p.get('dist', {}).get('url', '')) for p in (a, b)]
        if (urls[1].scheme != 'https' or urls[1].netloc not in
                {'api.github.com', 'downloads.wordpress.org', 'downloads.w.org'} or
                urls[0].netloc != urls[1].netloc or
                a.get('source', {}).get('url') != b.get('source', {}).get('url') or
                a.get('dist', {}).get('type') != b.get('dist', {}).get('type') or
                urls[0].path.rpartition('/')[0] != urls[1].path.rpartition('/')[0]):
            yield name + ': distribution source changed'


if __name__ == '__main__':
    base = json.loads(subprocess.check_output(['git', 'show', 'HEAD:composer.lock']))
    changes = sorted(reasons(packages(base), packages(json.loads(Path('composer.lock').read_text()))))
    for change in changes:
        print(change)
    raise SystemExit(bool(changes))
