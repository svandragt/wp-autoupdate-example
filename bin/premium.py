"""Probe a known affected version before trusting a premium plugin mapping."""
import json
from advisories import audit
from pathlib import Path
import re
import subprocess
import tempfile


def probe(slug, version):
    if not re.fullmatch('[a-z0-9-]+', slug):
        raise ValueError('Bad feed slug')
    name = 'wp-plugin/' + slug
    sources = json.loads(Path('composer.json').read_text())['repositories']
    endpoint = next(r['url'] for r in sources if r.get('name') == 'wpsecadv')
    with tempfile.TemporaryDirectory() as directory:
        config = {'name': 'example/probe', 'version': '1.0.0', 'repositories': [
            {'type': 'composer', 'url': endpoint},
            {'packagist.org': False}]}
        lock = {'packages': [{'name': name, 'version': version}], 'packages-dev': []}
        Path(directory, 'composer.json').write_text(json.dumps(config))
        Path(directory, 'composer.lock').write_text(json.dumps(lock))
        return (audit(directory)['advisories'] or {}).get(name, [])


def verify_feed():
    sample = probe('query-monitor', '3.20.3')
    reference = 'WPSECADV/WF/0b75cad9-9f76-4839-8eb2-40d84662846d/query-monitor'
    if not any(record['advisoryId'] == reference for record in sample):
        raise ValueError('WP Sec Adv historical check failed')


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
    verify_feed()
    entries = inventory()
    versions = {p['name']: p['version'] for p in read('composer.lock')['packages']}
    for name, entry in entries.items():
        if not entry.get('advisory_slug'):
            print(f'::warning::{name} needs manual vendor monitoring')
            continue
        issues, verified = coverage({name: entry}, versions)
        if issues or not verified:
            raise SystemExit(str(issues))
