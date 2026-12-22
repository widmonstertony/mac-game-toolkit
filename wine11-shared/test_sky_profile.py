import unittest
from sky_profile import BOTTLE, BOTTLES, TOUCH, merge


class SkyProfileTests(unittest.TestCase):
    def test_preserve_unrelated_values(self):
        for name in BOTTLES:
            old = dict(name=name, engineID=TOUCH, formatVersion=3,
                       environment={'OTHER': 'keep'}, pins=['existing'], fpsCap=30)
            updated = merge(old)
            self.assertEqual(merge(updated), updated)
            self.assertEqual(updated['pins'], old['pins'])
            self.assertEqual(updated['environment']['OTHER'], 'keep')
            self.assertTrue(updated['retinaAt100'])
            self.assertEqual(updated['environment']['SKY_NATIVE_RES'], '0')
            self.assertEqual(old['fpsCap'], 30)

    def test_default_bottle_is_unified(self):
        self.assertEqual(BOTTLE, 'FH6-Clean')

    def test_refuse_other_bottles(self):
        old = dict(name=BOTTLE, engineID=TOUCH, formatVersion=3)
        for change in [dict(name='OtherBottle'), dict(engineID='other'), dict(formatVersion=2)]:
            with self.assertRaises(ValueError):
                merge({**old, **change})


if __name__ == '__main__':
    unittest.main()
