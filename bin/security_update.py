"""Resolve only affected packages. Never install code in the resolver."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from advisories import audit
from candidate import packages, reasons
from urgent import guard

LOCK = Path('composer.lock')
COMPOSER = ['composer', '--no-cache', '--no-interaction', '--no-plugins', '--no-scripts']


def classify(lock, advisories):
    installed = packages(lock)
    targets = {}
    for name, records in (advisories or {}).items():
        item = installed[name]
        dist = item.get('dist', {})
        if (not re.fullmatch(r'[a-z0-9_.-]+/[a-z0-9_.-]+', name)
                or not re.fullmatch(r'v?[1-9]\d*(?:\.\d+){1,3}', item['version'])
                or item['type'] == 'composer-plugin' or dist.get('type') != 'zip'
                or not dist.get('url', '').startswith('https://') or not records):
            raise ValueError(f'{name} needs manual review')
        immediate = False
        for record in records:
            if (not record.get('advisoryId', '').startswith(('WPSECADV/WF/', 'PKSA-', 'GHSA-'))
                    or record.get('severity') not in ('low', 'medium', 'high', 'critical')):
                raise ValueError(f'{name} has incomplete advisory evidence')
            immediate |= record['severity'] in ('high', 'critical') or record.get('is_exploited') is True
        targets[name] = immediate
    return targets


def validate(old, new, targets):
    before, after = packages(old), packages(new)
    changes = set(before) ^ set(after)
    changes.update(n for n in before.keys() & after.keys() if before[n] != after[n])
    problems = list(reasons(before, after))
    if changes != set(targets) or problems:
        raise ValueError(f'Unexpected changes: {sorted(changes)}, {problems}')
    for name in changes:
        if name.startswith(('wp-theme/', 'wp-plugin/')):
            slug = name.split('/')[1]
            item = after[name]
            kind = 'plugin' if name.startswith('wp-plugin/') else 'theme'
            expected = f"https://downloads.wordpress.org/{kind}/{slug}.{item['version']}.zip"
            if item['dist']['url'] != expected:
                raise ValueError('Unexpected WordPress download identity')


def select(old, findings, attempt):
    """Preserve a reviewable subset when another fix needs human action."""
    targets = {}
    for name in sorted(findings):
        try:
            targets.update(classify(old, {name: findings[name]}))
        except ValueError as error:
            print(error, file=sys.stderr)
    if not targets:
        raise ValueError('No eligible security updates')
    try:
        attempt(targets)
        return targets
    except (ValueError, subprocess.CalledProcessError):
        if len(targets) == 1:
            raise
    accepted = {}
    for name in sorted(targets, key=lambda n: not targets[n]):
        trial = {**accepted, name: targets[name]}
        try:
            attempt(trial)
        except (ValueError, subprocess.CalledProcessError):
            print(f'{name} remains blocked. Check the monitoring issue.', file=sys.stderr)
        else:
            accepted = trial
    if not accepted:
        raise ValueError('No compatible fixes')
    attempt(accepted)
    return accepted


def resolve():
    baseline = LOCK.read_bytes()
    old = json.loads(baseline)
    findings = audit()['advisories']
    if not findings:
        raise ValueError('No confirmed affected versions')
    try:
        def attempt(targets):
            LOCK.write_bytes(baseline)
            resolve_group(baseline, old, targets)
            remaining = audit()['advisories'] or {}
            if set(remaining) != set(findings) - set(targets):
                raise ValueError('Candidate does not resolve exactly the selected findings')
        selected = select(old, findings, attempt)
        if selected.keys() != findings.keys():
            print('Partial fix for manual review. The full audit still blocks publication.')
    except BaseException:
        LOCK.write_bytes(baseline)
        raise


def include_core_pair(old, targets):
    # Roots pins the core payload to the wrapper's exact version.
    wrapper = 'roots/wordpress'
    payload = 'roots/wordpress-no-content'
    installed = packages(old)
    if (payload in targets and installed.get(wrapper, {}).get('require', {}).get(payload) == 'self.version'):
        return {**targets, wrapper: targets[payload]}
    return targets


def resolve_group(baseline, old, targets):
    targets = include_core_pair(old, targets)
    args = ['update', '--no-install', '--no-audit', '--no-progress', '--prefer-lowest']
    ranges = []
    for name in targets:
        version = packages(old)[name]['version'].lstrip('v')
        ranges.append(f"{name}:>{version} <{int(version.split('.')[0])+1}")
    try:
        # Discover possible versions only. This preview lock is never uploaded or installed.
        subprocess.run(COMPOSER + args + ['--no-cooldown'] + ranges, check=True)
        preview = json.loads(LOCK.read_bytes())
        validate(old, preview, targets)
        versions = {name: packages(preview)[name]['version'] for name in targets}
        LOCK.write_bytes(baseline)
        ignore = {n: {'constraint': versions[n], 'reason': 'Verified high priority advisory'}
                  for n in targets if targets[n]}
        cooldown = {'period': '24 hours', 'ignore': ignore}
        # Project policy wins over global settings, so apply the shorter period
        # to the temporary root only. Only the allow-listed packages may move.
        config = Path('composer.json')
        original = config.read_bytes()
        local = json.loads(original)
        local['config']['policy']['cooldown'] = cooldown
        try:
            config.write_text(json.dumps(local))
            subprocess.run(COMPOSER + args + [f'{k}:{v}' for k, v in versions.items()], check=True)
        finally:
            config.write_bytes(original)
        approved = json.loads(LOCK.read_bytes())
        validate(old, approved, targets)
        LOCK.write_bytes(baseline)
        with tempfile.TemporaryDirectory() as home:
            rules = {name: {'constraint': version, 'reason': 'Passed targeted release policy'}
                     for name, version in versions.items()}
            Path(home, 'config.json').write_text(json.dumps(
                {'config': {'policy': {'cooldown': {'ignore': rules}}}}))
            subprocess.run(COMPOSER + args + [f'{k}:{v}' for k, v in versions.items()],
                           env=dict(os.environ, COMPOSER_HOME=home), check=True)
        final = json.loads(LOCK.read_bytes())
        validate(old, final, targets)
        if packages(final) != packages(approved):
            raise ValueError('Final packages differ from approved packages')
        guard()
        subprocess.run(COMPOSER + ['validate', '--no-check-publish'], check=True)
    except BaseException:
        LOCK.write_bytes(baseline)
        raise


if __name__ == '__main__':
    if sys.argv[1] == 'resolve':
        resolve()
    else:
        candidate = LOCK.read_bytes()
        try:
            LOCK.write_bytes(subprocess.check_output(['git', 'show', 'HEAD:composer.lock']))
            resolve()
            if json.loads(LOCK.read_bytes()) != json.loads(candidate):
                raise ValueError('Independent resolution disagrees')
        finally:
            LOCK.write_bytes(candidate)
