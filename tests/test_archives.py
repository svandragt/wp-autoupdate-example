from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo, BadZipFile
from plugin_zip import inspect


class Archive(unittest.TestCase):
    def test_bad_files(self):
        entry = dict(slug='demo-pro', entry='demo-pro.php', plugin_name='Demo Pro')
        link = ZipInfo('demo-pro/link')
        link.external_attr = 0o120777 << 16
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'archive.zip'
            path.write_bytes(b'broken')
            with self.assertRaises(BadZipFile):
                inspect(path, entry)
            for bad in ('demo-pro/../file', '/file', 'elsewhere/file', link, 'demo-pro/DEMO-pro.php'):
                with ZipFile(path, 'w') as archive:
                    archive.write('tests/fixtures/demo-pro.php', 'demo-pro/demo-pro.php')
                    archive.writestr(bad, 'unexpected')
                with self.assertRaises(ValueError):
                    inspect(path, entry)
            with ZipFile(path, 'w') as archive:
                archive.write('tests/fixtures/demo-pro.php', 'demo-pro/demo-pro.php')
            self.assertEqual(inspect(path, entry)[0], '1.0.0')
            with self.assertRaises(ValueError):
                inspect(path, dict(entry, plugin_name='Other'))
