import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import contrast_check as cc

class ContrastTests(unittest.TestCase):
    def test_black_on_white_is_21(self):
        self.assertAlmostEqual(cc.ratio('#000000', '#ffffff'), 21.0, places=1)
    def test_same_color_is_1(self):
        self.assertAlmostEqual(cc.ratio('#4a2c6d', '#4a2c6d'), 1.0, places=3)
    def test_light_gray_on_white_fails(self):
        self.assertLess(cc.ratio('#ffffff', '#cccccc'), 4.5)
    def test_all_catalog_palettes_pass(self):
        root = os.path.join(os.path.dirname(__file__), '..', 'build_catalog_pack.py')
        for name, _, _, _, ok in cc.check(cc.load_palettes(root)):
            self.assertTrue(ok, name)

if __name__ == '__main__':
    unittest.main()
