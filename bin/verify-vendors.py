"""Optional informational adapter. Invoke a separately installed, trusted verifier."""
import argparse
import json
import subprocess
from archives import verify, read, packages

parser = argparse.ArgumentParser()
parser.add_argument('verifier')
parser.add_argument('--registry', action='store_true')
args = parser.parse_args()
verify()
for pkg in packages(read('composer.json')):
    cmd = [args.verifier, '--slug='+pkg['name'].split('/')[1], '--version='+pkg['version'],
           '--zip='+pkg['dist']['url']]
    if args.registry:
        cmd.append('--registry')
    check = subprocess.run(cmd, capture_output=True, text=True)
    result = json.loads(check.stdout) if check.stdout else {'error': 'inspection unavailable'}
    print(json.dumps({'package': pkg['name'], 'result': result, 'exit': check.returncode}))
