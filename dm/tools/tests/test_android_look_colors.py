"""The Overhaul look is dark whatever the phone's mode is: every palette colour that differs between light and dark has one of the look's own in its place."""
import re
import unittest
import launcher_src

MAIN = launcher_src.APP / 'main'


class LookColors(unittest.TestCase):
    def test_no_light_mode_colour_reaches_the_dark_look(self):
        night = set(re.findall(r'<color name="(bn_\w+)"', (MAIN / 'res/values-night/colors.xml').read_text()))
        ui = (MAIN / 'java/dev/nxnative/android/Ui.java').read_text()
        mapped = set(re.findall(r'\{R\.color\.(bn_\w+), R\.color\.groups_\w+\}', ui))
        self.assertTrue(night)
        self.assertEqual(night - mapped, set())


if __name__ == '__main__':
    unittest.main()
