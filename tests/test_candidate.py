import unittest
from candidate import reasons


class Candidate(unittest.TestCase):
    def test_publication_time_only(self):
        package = dict(version='1.2', type='library',
                       dist=dict(type='zip', url='https://api.github.com/repos/x/y/zipball/abc'))
        published = dict(package, **{'published-time': '2026-12-26T00:00:00Z'})
        republished = dict(package, **{'published-time': '2026-12-27T00:00:00Z'})
        for old, new in [(package, published), (published, republished), (published, package)]:
            with self.subTest(old=old, new=new):
                self.assertEqual(list(reasons({'x': old}, {'x': new})), [])

    def test_same_version_change_with_publication_time(self):
        url = 'https://api.github.com/repos/x/y/zipball/abc'
        old = dict(version='1.2', type='library',
                   dist=dict(type='zip', url=url, reference='abc'))
        old['published-time'] = '2026-12-26T00:00:00Z'
        new = dict(old, dist=dict(old['dist'], reference='def'))
        new['published-time'] = '2026-12-27T00:00:00Z'
        self.assertEqual(list(reasons({'x': old}, {'x': new})),
                         ['x: downgrade, major or same-version change'])

    def test_review(self):
        old = dict(version='1.2', type='library', dist=dict(type='zip', url='https://api.github.com/repos/x/y/zipball/abc'))
        new = dict(old, version='1.3')
        self.assertFalse(list(reasons({'x': old}, {'x': new})))
        for change in [dict(version='1.1'), dict(version='2.0'), dict(type='composer-plugin'),
                       dict(dist=dict(type='zip', url='https://example.org/a.zip'))]:
            self.assertTrue(list(reasons({'x': old}, {'x': dict(new, **change)})))
