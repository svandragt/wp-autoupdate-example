import unittest
from candidate import reasons


class Candidate(unittest.TestCase):
    def test_review(self):
        old = dict(version='1.2', type='library', dist=dict(type='zip', url='https://api.github.com/repos/x/y/zipball/abc'))
        new = dict(old, version='1.3')
        self.assertFalse(list(reasons({'x': old}, {'x': new})))
        for change in [dict(version='1.1'), dict(version='2.0'), dict(type='composer-plugin'),
                       dict(dist=dict(type='zip', url='https://example.org/a.zip'))]:
            self.assertTrue(list(reasons({'x': old}, {'x': dict(new, **change)})))
