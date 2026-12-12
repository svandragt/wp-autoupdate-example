import unittest
from security_update import classify, validate


class Targeted(unittest.TestCase):
    def setUp(self):
        self.name = 'wp-plugin/demo'
        self.old = self.lock('1.0')
        self.new = self.lock('1.1')

    def lock(self, version):
        return {'packages-dev': [], 'packages': [dict(name=self.name, type='wordpress-plugin',
                version=version, dist=dict(type='zip', url=f'https://downloads.wordpress.org/plugin/demo.{version}.zip'))]}

    def test_priority(self):
        for severity in ('low','medium','high','critical'):
            record = dict(advisoryId='PKSA-test', severity=severity)
            result = classify(self.old, {self.name: [record]})
            self.assertEqual(result[self.name], severity in ('high','critical'))
            record['is_exploited'] = True
            self.assertTrue(classify(self.old, {self.name: [record]})[self.name])

    def test_manual(self):
        with self.assertRaises(ValueError):
            classify(self.old, {self.name: [dict(advisoryId='unknown')]})
        with self.assertRaises(ValueError):
            classify(self.old, {self.name: [dict(advisoryId='unknown', severity='high')]})
        self.old['packages'][0]['dist']['url'] = './private/demo.zip'
        with self.assertRaises(ValueError):
            classify(self.old, {self.name: [dict(advisoryId='PKSA-test', severity='critical')]})

    def test_scope(self):
        validate(self.old, self.new, {self.name})
        for bad in (self.old, self.lock('2.0'), self.lock('0.9')):
            with self.assertRaises(ValueError):
                validate(self.old, bad, {self.name})
        self.new['packages'][0]['dist']['url'] = 'https://downloads.wordpress.org/plugin/other.zip'
        with self.assertRaises(ValueError):
            validate(self.old, self.new, {self.name})

    def test_blocked_sibling(self):
        from security_update import select
        old = self.lock('1.0')
        old['packages'].append(dict(old['packages'][0], name='wp-plugin/blocked'))
        findings = {p['name']: [dict(advisoryId='PKSA-demo', severity='high')] for p in old['packages']}
        def attempt(group):
            if 'wp-plugin/blocked' in group:
                raise ValueError('no patch')
        self.assertEqual(select(old, findings, attempt), {self.name: True})

    def test_wordpress_payload(self):
        from security_update import include_core_pair
        core = 'roots/wordpress-no-content'
        wrapper = 'roots/wordpress'
        self.old['packages'].append(dict(name=wrapper, require={core: 'self.version'}))
        self.assertEqual(include_core_pair(self.old, {core: True}), {core: True, wrapper: True})
        self.assertEqual(include_core_pair(self.old, {self.name: False}), {self.name: False})
