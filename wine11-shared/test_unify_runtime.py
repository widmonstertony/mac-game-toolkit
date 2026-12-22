import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import unify_runtime


class UnifyRuntimeTests(unittest.TestCase):
    def test_find_broken_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / 'real.txt'
            target.write_text('ok')
            (root / 'good').symlink_to(target)
            (root / 'bad').symlink_to(root / 'missing.txt')
            broken = unify_runtime.find_broken_symlinks(root)
            self.assertEqual(len(broken), 1)
            self.assertTrue(broken[0][0].endswith('bad'))

    def test_check_unified_stellar_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hb = root / 'Highball'
            steam = root / 'Steam'
            bottle = hb / 'bottles' / 'FH6-Clean'
            (bottle / 'drive_c/highball/ngx').mkdir(parents=True)
            (bottle / 'drive_c/highball/ngx/nvngx.dll').write_bytes(b'MZ')
            (bottle / 'dosdevices').mkdir(parents=True)
            steam.mkdir(parents=True)
            (bottle / 'dosdevices/s:').symlink_to(steam)
            compat = steam / 'steamapps/compatdata/3489700'
            compat.mkdir(parents=True)
            (compat / 'pfx').symlink_to(bottle)
            self.assertTrue(unify_runtime.check_unified_stellar_prefix(hb, steam))

    def test_check_macxus_fh6_verifies_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hb = root / 'Highball'
            sky = hb / 'engines' / unify_runtime.TOUCH
            sky.mkdir(parents=True)
            sample = sky / 'sample.bin'
            sample.write_bytes(b'hello')
            digest = hashlib.sha256(b'hello').hexdigest()
            macxus = root / 'MACxus'
            macxus.mkdir()
            (macxus / 'local-highball.json').write_text(json.dumps({
                'engineRoot': str(sky),
                'sha256': {str(sample): digest},
            }))
            self.assertTrue(unify_runtime.check_macxus_fh6(hb, macxus))
            sample.write_bytes(b'tampered')
            with self.assertRaises(ValueError):
                unify_runtime.check_macxus_fh6(hb, macxus)


if __name__ == '__main__':
    unittest.main()
