"""python3 tools/test_arch.py: the dependency check finds a wrong link, and does not take comments, strings or nested classes for links"""
import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arch

RULES = {'base': {'uses': [], 'files': ['Json', 'gfx/*']}, 'home': {'uses': ['base'], 'files': ['Main*']}}


class Arch(unittest.TestCase):
    def test_module_of(self):
        self.assertEqual(['base', 'home', 'base', None], [arch.module_of(p, RULES) for p in ('Json', 'MainActivity', 'dm/gfx/x', 'Other')])

    def test_wrong_link_in_java(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'android/app/src/main' / arch.JAVA_PACKAGE; (folder / 'home').mkdir(parents=True)
            (folder / 'Json.java').write_text('class Json { /* Page */ String s = "Page"; void f() { MainActivity.draw(); } }\n')
            (folder / 'MainActivity.java').write_text('class MainActivity { class Page {} Json j; Page p; }\n')
            (folder / 'home/Page.java').write_text('class Page { MainActivity m; }\n')
            _, _, links, wrong = arch.measure('launcher', Path(tmp), RULES)
        self.assertEqual({('base', 'home'): {'Json MainActivity'}}, wrong)
        self.assertEqual({('base', 'home'), ('home', 'base')}, set(links))


if __name__ == '__main__': unittest.main()
