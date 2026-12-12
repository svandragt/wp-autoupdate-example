"""Scan without write access. Reconcile issues separately on the default branch."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from premium import coverage
from urgent import environment


def read(path):
    return json.loads(Path(path).read_text())


def review(config, reviews, today):
    ignored = config['config']['policy']['advisories']['ignore-id']
    for key, policy in ignored.items():
        entry = reviews.get(key, {})
        if not (entry.get('owner') and policy.get('reason') and
                datetime.date.fromisoformat(entry.get('review_by', '1970-01-01')) > today):
            yield key


def findings(report, lock):
    prod = {p['name']: p['version'] for p in lock['packages']}
    dev = {p['name']: p['version'] for p in lock['packages-dev']}
    for field in ('advisories', 'ignored-advisories'):
        for name, records in (report.get(field) or {}).items():
            for record in records:
                key = record['advisoryId']
                scope = 'production' if name in prod else 'development'
                affected = record['affectedVersions']
                detail = (f"{name} {prod.get(name, dev.get(name))} ({scope}) — {key}. "
                          f"Severity: {record.get('severity') or 'unknown'}. "
                          f"Affected range: {affected}. Check the advisory for a fixed release.")
                if field == 'advisories':
                    yield f'{name}/{key}', detail
                else:
                    print('Ignored:', detail, record.get('ignoreReason'))


def accepted(entry, today):
    return bool(entry.get("owner") and entry.get("mitigation") and
                datetime.date.fromisoformat(entry.get("review_by", "1970-01-01")) > today)


def eligible(report, now):
    age = now - datetime.datetime.fromisoformat(report["checked"])
    return (datetime.timedelta() <= age < datetime.timedelta(hours=1)
            and report["complete"] and report["covered"] and not report["issues"])


def scan(candidate=False):
    issues = {}
    affected = False
    complete = True
    for key in review(read('composer.json'), read('advisory-reviews.json'), datetime.date.today()):
        issues['review/' + key] = 'Exception review overdue or incomplete for ' + key
    cmd = ['composer', '--no-cache', '--no-plugins', '--no-scripts', '--no-interaction']
    result = subprocess.run(cmd + ['audit', '--locked', '--format=json'], capture_output=True, text=True)
    print(result.stderr, file=sys.stderr)
    try:
        report = json.loads(result.stdout)
        if ('advisories' not in report or result.returncode not in (0, 1) or
                (result.returncode and not report['advisories']) or
                any(word in result.stderr.lower() for word in ('could not', 'failed to', 'cached', 'not fully loaded'))):
            raise ValueError('Incomplete audit')
        issues.update(findings(report, read('composer.lock')))
        affected = bool(report['advisories'])
    except (ValueError, KeyError, TypeError):
        complete = False
        issues['audit'] = 'Composer audit unavailable or incomplete. Check feed and policy errors.'
    lock = read('composer.lock')
    entries = read('private/plugins.json') if Path('private/plugins.json').exists() else {}
    premium, covered = coverage(entries, {p['name']: p['version'] for p in lock['packages']})
    exceptions = read('coverage-exceptions.json')
    accepted_names = []
    for name, entry in entries.items():
        if not entry.get('advisory_slug') and accepted(exceptions.get(name, {}), datetime.date.today()):
            premium.pop('coverage/' + name, None)
            accepted_names.append(name)
    covered = not any(k.startswith('coverage/') for k in premium)
    issues.update(premium)
    report = dict(affected=affected, issues=issues, complete=complete, covered=covered, accepted=accepted_names,
                  checked=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  composer='unavailable' if not complete else 'affected' if any(
                      '(production)' in msg or '(development)' in msg for msg in issues.values()
                  ) else 'clean',
                  premium={name: ('exception' if name in accepted_names else
                                  'unknown' if 'coverage/' + name in premium else
                                  'affected' if any(k.startswith(name + '/') for k in premium) else 'clean')
                           for name in entries})
    if candidate:
        return report
    with environment() as env:
        resolution = subprocess.run(cmd + ['update', '--dry-run', '--no-audit', '--no-install'], env=env)
    if resolution.returncode:
        issues['resolution'] = 'Dependency resolution failed. Check cooldown, constraints and advisories.'
    return report


def gh(*args):
    return subprocess.check_output(['gh', 'api', *args], text=True)


def reconcile(report, api=gh):
    repo = os.environ['GITHUB_REPOSITORY']
    path = f'repos/{repo}/issues'
    run = f"https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    marker = '<!-- dependency-monitor:'
    current = {}
    for page in json.loads(api('--paginate', '--slurp', path + '?state=open&per_page=100')):
        for issue in page:
            body = issue.get('body') or ''
            if issue['user']['login'] == 'github-actions[bot]' and body.startswith(marker) and 'pull_request' not in issue:
                current[body.splitlines()[0]] = issue
    for key, detail in report['issues'].items():
        tag = marker + hashlib.sha256(key.encode()).hexdigest() + ' -->'
        old = current.pop(tag, None)
        summary = ' '.join(detail.split()).replace('@', '＠')[:1500]
        body = f'{tag}\n{summary}\n\nFirst detected on main: {run}'
        if old:
            if old['body'].splitlines()[1:2] == [summary]:
                continue
            body = f'{tag}\n{summary}\n\nUpdated on main: {run}'
        target = path + '/' + str(old['number']) if old else path
        api('-X', 'PATCH' if old else 'POST', target, '-f', 'title=Dependency monitor — ' + summary[:170],
            '-f', 'body=' + body)
    if report['complete']:
        for issue in current.values():
            if not report.get('covered', True) and ('(production)' in issue['body'] or 'unmonitored' in issue['body']):
                continue
            api('-X', 'PATCH', path + '/' + str(issue['number']), '-f', 'state=closed')


if __name__ == '__main__':
    if sys.argv[1] == 'candidate':
        report = scan(candidate=True)
        print(json.dumps(report, indent=2))
        sys.exit(not eligible(report, datetime.datetime.now(datetime.timezone.utc)))
    elif sys.argv[1] == 'scan':
        try:
            data = scan()
        except Exception as error:
            print(error, file=sys.stderr)
            data = {'complete': False, 'issues': {'scan': 'Monitor failed. Check the workflow log.'}}
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
                print('affected=' + str(data.get('affected', False)).lower(), file=stream)
        Path(sys.argv[2]).write_text(json.dumps(data))
        print(json.dumps(data, indent=2))
    elif sys.argv[1] == 'report':
        data = read(sys.argv[2])
        reconcile(data)
        if data['complete'] and data.get('covered') and os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
                print('evidence=complete', file=stream)
        sys.exit(bool(data['issues']) or not data['complete'])
    else:
        sys.exit(any(review(read('composer.json'), read('advisory-reviews.json'), datetime.date.today())))
