"""A dialog with a message shows no list: Android then never attaches the ListView (the Shaders dialog closed the app, its choices would have been invisible)."""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / 'android/app/src'
LIST = re.compile(r'\.set(Items|SingleChoiceItems|MultiChoiceItems|Adapter)\(')


def own_calls(text, start):
    """The builder's own chain from start: what its arguments hold is left out"""
    out, depth = '', 0
    for c in text[start:]:
        if c in ')}':
            depth -= 1
        if depth < 0 or depth == 0 and c == ';':
            break
        if depth == 0:
            out += c
        if c in '({':
            depth += 1
    return out


class Dialogs(unittest.TestCase):
    def test_no_dialog_has_a_message_and_a_list(self):
        seen, both = 0, []
        for f in SRC.glob('*/java/**/*.java'):
            text = f.read_text(encoding='utf-8')
            for m in re.finditer(r'new (?:PadFocus|AlertDialog)\.Builder(?=\()', text):
                calls = own_calls(text, m.end())
                seen += 1
                if '.setMessage(' in calls and LIST.search(calls):
                    both.append('%s:%d' % (f.name, text.count('\n', 0, m.start()) + 1))
        self.assertGreater(seen, 20)
        self.assertEqual(both, [])


if __name__ == '__main__':
    unittest.main()
