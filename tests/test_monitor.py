import datetime
import json
import os
import unittest
from unittest.mock import patch, Mock
import monitor


class Monitor(unittest.TestCase):
    def test_expired(self):
        self.assertTrue(list(monitor.review(monitor.read('composer.json'),
                             monitor.read('advisory-reviews.json'), datetime.date.max)))

    @patch('monitor.subprocess.run')
    def test_outage_and_resolution(self, run):
        run.side_effect = [Mock(returncode=1, stdout='', stderr='offline'), Mock(returncode=2)]
        report = monitor.scan()
        self.assertFalse(report['complete'])
        self.assertTrue({'audit', 'resolution'} <= report['issues'].keys())

    @patch.dict(os.environ, GITHUB_REPOSITORY='example/test', GITHUB_RUN_ID='1')
    def test_lifecycle(self):
        record = {'advisoryId': 'test', 'affectedVersions': '*'}
        data = {'advisories': {'example/test': [record]}}
        lock = {'packages': [{'name': 'example/test', 'version': '1'}], 'packages-dev': []}
        report = {'issues': dict(monitor.findings(data, lock)), 'complete': True}
        api = Mock(return_value='[[]]')
        monitor.reconcile(report, api)
        body = api.call_args.args[-1][5:]
        self.assertIn('production', body)
        api.return_value = json.dumps([[{'user': {'login': 'github-actions[bot]'}, 'number': 7, 'body': body}]])
        api.reset_mock()
        monitor.reconcile(report, api)
        monitor.reconcile({'issues': {}, 'complete': False}, api)
        self.assertEqual(api.call_count, 2)
        monitor.reconcile({'issues': {}, 'complete': True}, api)
        self.assertEqual(api.call_args.args[-1], 'state=closed')

    def test_publication(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        clean = dict(checked=now.isoformat(), complete=True, covered=True, issues={})
        self.assertTrue(monitor.eligible(clean, now))
        for change in [dict(complete=False), dict(covered=False), dict(issues={'pkg': 'affected'}),
                       dict(checked=(now - datetime.timedelta(hours=2)).isoformat())]:
            self.assertFalse(monitor.eligible(dict(clean, **change), now))
        self.assertFalse(monitor.accepted(dict(owner='support', mitigation='watch vendor',
                                               review_by='2020-01-01'), now.date()))
