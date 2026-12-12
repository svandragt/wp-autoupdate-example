import datetime as dt
import unittest
from urgent import active, WINDOW
from premium import coverage


class Security(unittest.TestCase):
    def test_expire(self):
        now = dt.datetime.now(dt.timezone.utc)
        data = {'test/pro': dict(version='1.2.3', advisory='test', released=now.isoformat(),
                                 evidence='https://example.org')}
        self.assertEqual(active(data, now)['test/pro']['constraint'], '1.2.3')
        self.assertFalse(active(data, now + WINDOW))
        data['test/pro']['version'] = '*'
        with self.assertRaises(ValueError):
            active(data, now)

    def test_probe(self):
        entry = dict(advisory_slug='pro', historical=dict(id='a', version='1.0'))
        record = dict(advisoryId='a', affectedVersions='<2.0')
        def probe(slug, version):
            return [record] if version == '1.0' else []
        self.assertEqual(coverage({'pro': entry}, {'pro': '2.0'}, probe), ({}, True))
        self.assertIn('pro/a', coverage({'pro': entry}, {'pro': '1.0'}, probe)[0])
        self.assertFalse(coverage({'pro': entry}, {}, lambda *args: [])[1])

    def test_real_composer_scope(self):
        import json
        from pathlib import Path
        import subprocess
        import tempfile
        from urgent import environment
        from unittest.mock import patch
        import shutil
        if not shutil.which('composer'):
            self.skipTest('Requires Composer 2.11')
        with tempfile.TemporaryDirectory() as directory:
            released = dt.datetime.now(dt.timezone.utc).isoformat()
            for version, expected in [('1.1.0', True), ('1.1.1', False)]:
                package = {'name': 'demo/test', 'time': released, 'version': version,
                           'dist': {'type': 'zip', 'url': './demo.zip'}}
                config = {'name': 'demo/root', 'require': {'demo/test': version},
                          'repositories': [{'type': 'package', 'package': package}, {'packagist.org': False}],
                          'config': {'policy': {'cooldown': {'period': '3 days'}}}}
                Path(directory, 'composer.json').write_text(json.dumps(config))
                rules = {'demo/test': {'constraint': '1.1.0', 'reason': 'test advisory'}}
                with patch('urgent.exceptions', return_value=rules), environment() as env:
                    run = subprocess.run(['composer', 'update', '--no-install', '--no-audit', '--no-plugins'],
                                         cwd=directory, capture_output=True, text=True, env=env)
                self.assertEqual(run.returncode == 0, expected, run.stderr)
                if not expected:
                    self.assertIn('cooldown', run.stderr)
