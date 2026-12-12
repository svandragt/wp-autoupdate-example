"""Probe a known affected version before trusting a premium plugin mapping."""
import json
from pathlib import Path
import re
import subprocess
import tempfile


def probe(slug, version):
    if not re.fullmatch('[a-z0-9-]+', slug):
        raise ValueError('Bad feed slug')
    name = 'wp-plugin/' + slug
    with tempfile.TemporaryDirectory() as directory:
        config = {'name': 'example/probe', 'version': '1.0.0', 'repositories': [
            {'type': 'composer', 'url': 'https://repo-wpsecadv.typist.tech'},
            {'packagist.org': False}]}
        lock = {'packages': [{'name': name, 'version': version}], 'packages-dev': []}
        Path(directory, 'composer.json').write_text(json.dumps(config))
        Path(directory, 'composer.lock').write_text(json.dumps(lock))
        result = subprocess.run(['composer', '--no-cache', '--no-plugins', '--no-scripts', 'audit', '--locked',
                                 '--format=json'], cwd=directory, capture_output=True, text=True, timeout=90)
        if result.returncode not in (0, 1) or any(x in result.stderr.lower() for x in
                ('could not', 'failed to', 'cached', 'not fully loaded')):
            raise ValueError('Feed unavailable')
        records = (json.loads(result.stdout)['advisories'] or {}).get(name, [])
        if result.returncode and not records:
            raise ValueError('Incomplete response')
        return records


def coverage(entries, versions, query=probe):
    problems = {}
    complete = True
    for name, entry in entries.items():
        try:
            slug = entry['advisory_slug']
            sample = entry['historical']
            if sample['id'] not in {r['advisoryId'] for r in query(slug, sample['version'])}:
                raise ValueError('Historical advisory missing')
            for record in query(slug, versions[name]):
                key = record['advisoryId']
                problems[name + '/' + key] = (f"{name} {versions[name]} (production) — {key}. "
                    f"Affected range: {record['affectedVersions']}. Obtain a fixed ZIP from the vendor.")
        except (KeyError, TypeError, ValueError, subprocess.TimeoutExpired):
            complete = False
            problems['coverage/' + name] = f'{name} unmonitored. Verify coverage and subscribe to vendor notices.'
    return problems, complete


if __name__ == '__main__':
    from archives import inventory, read
    entries = inventory()
    versions = {p['name']: p['version'] for p in read('composer.lock')['packages']}
    for name, entry in entries.items():
        if not entry.get('advisory_slug'):
            print(f'::warning::{name} needs manual vendor monitoring')
            continue
        issues, verified = coverage({name: entry}, versions)
        if issues or not verified:
            raise SystemExit(str(issues))
