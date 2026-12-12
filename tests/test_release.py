import tempfile
from pathlib import Path
import unittest
from release import inventory, compare


class Integrity(unittest.TestCase):
    def test_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            media = root/'wp-content/uploads'
            media.mkdir(parents=True)
            code = root/'index.php'
            code.write_text('v1')
            expected = inventory(root)
            (media/'photo.jpg').write_bytes(b'photo')
            self.assertEqual(expected, inventory(root))
            code.write_text('v2')
            self.assertEqual(compare(expected, inventory(root))['modified'], ['index.php'])
            code.unlink()
            extra = media/'unexpected.php'
            extra.touch()
            diff = compare(expected, inventory(root))
            self.assertEqual(diff['missing'], ['index.php'])
            self.assertEqual(diff['added'], ['wp-content/uploads/unexpected.php'])
            extra.unlink()
            code.write_text('v1')
            self.assertEqual(expected, inventory(root))
