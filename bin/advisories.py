"""Shared uncached Composer audit with a bounded retry for incomplete responses."""
import json
import subprocess
import time


def audit(directory=None):
    command = ['composer', '--no-cache', '--no-plugins', '--no-scripts', '--no-interaction',
               'audit', '--locked', '--format=json']
    for attempt in range(2):
        try:
            result = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=90)
            data = json.loads(result.stdout)
            records = data['advisories']
            if (result.returncode not in (0, 1) or bool(result.returncode) != bool(records)
                    or (records != [] and not isinstance(records, dict))
                    or any(word in result.stderr.lower() for word in
                           ('could not', 'failed to', 'cached', 'not fully loaded', 'timed out'))):
                raise ValueError('Incomplete Composer audit')
            return data
        except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
            if attempt:
                raise ValueError('Advisory audit unavailable after retry') from error
            time.sleep(2)
