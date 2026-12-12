"""Apply only live, exact-version exceptions through an ephemeral Composer home."""
from contextlib import contextmanager
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

WINDOW = dt.timedelta(days=3)


def active(records, now):
    result = {}
    for name, record in records.items():
        version = record['version']
        released = dt.datetime.fromisoformat(record['released'])
        if not (re.fullmatch(r'[a-z0-9_.-]+/[a-z0-9_.-]+', name)
                and re.fullmatch(r'v?[0-9]+(?:\.[0-9]+){1,3}', version)
                and record['advisory'].strip() and record['evidence'].startswith('https://')
                and released.tzinfo and released <= now):
            raise ValueError('Incomplete or unsafe exception for ' + name)
        if released + WINDOW > now:
            result[name] = {'constraint': version, 'reason': record['advisory']}
    return result


def exceptions():
    return active(json.loads(Path('emergency.json').read_text()), dt.datetime.now(dt.timezone.utc))


@contextmanager
def environment():
    rules = exceptions()
    if not rules:
        yield os.environ.copy()
        return
    with tempfile.TemporaryDirectory() as home:
        policy = {'config': {'policy': {'cooldown': {'ignore': rules}}}}
        Path(home, 'config.json').write_text(json.dumps(policy))
        yield dict(os.environ, COMPOSER_HOME=home)


def guard():
    lock = json.loads(Path('composer.lock').read_text())
    versions = {p['name']: p['version'] for p in lock['packages'] + lock['packages-dev']}
    for name, rule in exceptions().items():
        if versions.get(name) != rule['constraint']:
            raise ValueError('Emergency version changed during cooldown: ' + name)


if __name__ == '__main__':
    if sys.argv[1] == 'guard':
        guard()
    else:
        with environment() as env:
            args = sys.argv[1:]
            if args[0] == 'fix':
                name = args[1]
                version = exceptions()[name]['constraint']
                args = ['update', name + ':' + version, '--no-interaction', '--no-install', '--no-scripts', '--no-plugins']
            subprocess.run(['composer', *args], env=env, check=True)
        guard()
