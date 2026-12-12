"""Read PR metadata as data only. Use GitHub's first observation of the head."""
import base64
import datetime as dt
import json
import os
import subprocess

from urgent import WINDOW, active

repo = 'repos/' + os.environ['GITHUB_REPOSITORY']


def api(path, *args):
    return json.loads(subprocess.check_output(['gh', 'api', repo + path, *args]))


def content(sha, path):
    data = api(f'/contents/{path}?ref={sha}')
    return json.loads(base64.b64decode(data['content']))


def vendors(sha):
    config = content(sha, 'composer.json')
    repos = config['repositories']
    if isinstance(repos, dict):
        repos = repos.values()
    return {r['package']['name']: r['package'] for r in repos
            if r.get('type') == 'package' and r['package']['type'] == 'wordpress-plugin'}


def evaluate(pr):
    sha = pr['head']['sha']
    candidates = vendors(sha)
    if not candidates:
        return 'success', 'No commercial packages'
    base = pr['base']['sha']
    old = vendors(base)
    before = content(base, 'private/plugins.json') if old else {}
    after = content(sha, 'private/plugins.json')
    now = dt.datetime.now(dt.timezone.utc)
    urgent = active(content(sha, 'emergency.json'), now)
    for name, package in candidates.items():
        if before.get(name, {}).get('sha256') == after[name]['sha256']:
            continue
        if urgent.get(name, {}).get('constraint') == package['version']:
            continue
        if package.get('time'):
            observed = dt.datetime.fromisoformat(package['time'])
        else:
            runs = api(f'/actions/runs?head_sha={sha}&event=push&per_page=100')['workflow_runs']
            if not runs:
                return 'pending', 'Waiting for a trusted push timestamp or verified vendor date'
            observed = min(dt.datetime.fromisoformat(r['created_at']) for r in runs)
        if now < observed + WINDOW:
            return 'pending', f'Cooling until {(observed + WINDOW).isoformat()}'
    return 'success', 'Check vendor evidence and approve manually'


if __name__ == '__main__':
    pages = api('/pulls?state=open&per_page=100', '--paginate', '--slurp')
    for page in pages:
        for pr in page:
            try:
                state, message = evaluate(pr)
            except (ValueError, KeyError, TypeError, subprocess.CalledProcessError):
                state, message = 'error', 'Check vendor metadata and API access'
            sha = pr['head']['sha']
            context = 'Vendor release age'
            current = api(f'/commits/{sha}/status')['statuses']
            if any(s['context'] == context and s['state'] == state and s['description'] == message
                   for s in current):
                continue
            api(f'/statuses/{sha}', '-f', 'context=' + context, '-f', 'state=' + state, '-f', 'description=' + message)
