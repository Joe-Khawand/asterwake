#!/usr/bin/env python3
"""No system function is replaced twice. The loader ends every game at its start over a doubled entry (loader.c, "duplicate entry in the forced takeover list"),
and two branches that each add the same function merge without a conflict and compile.
ponytail: a name that a macro puts together from pieces (CV_READ, about 20 of 1,760) is not read here; the list in a linked library has them all."""
import re, unittest
from collections import defaultdict
from pathlib import Path

HOST = Path(__file__).resolve().parents[2]   # dm/
DEFINE = re.compile(r'^[ \t]*#[ \t]*define[ \t]+(\w+)\((\w+)[^)]*\)((?:.*\\\n)*.*)', re.M)
COMMENT = re.compile(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/', re.S)


def replaced(text, shared=()):
    """names that a file's macros hand to HLE_FORCE as their first argument; a macro of the file's own counts when its body passes its first parameter on"""
    text = COMMENT.sub(lambda m: m[0] if m[0][0] == '"' else ' ', text)
    takes = {'HLE_FORCE', 'HLE_FORCE_BIG', 'HLE_FORCE_ALIAS', *shared}; defines = DEFINE.findall(text)
    while more := {n for n, first, body in defines if n not in takes and re.search(rf'\b({"|".join(takes)})\(\s*{first}\s*,', body)}: takes |= more
    return re.findall(rf'\b(?:{"|".join(sorted(takes))})\(\s*"([^"]+)"', DEFINE.sub('', text))


def doubled(files):
    where = defaultdict(list)
    for f in files:
        for n in replaced(f.read_text(errors='replace')): where[n].append(f.name)
    return {n: w for n, w in where.items() if len(w) > 1}


class Unique(unittest.TestCase):
    def test_every_function_is_replaced_once(self):
        files = [f for d in ('host', 'gfx') for f in sorted((HOST / d).rglob('*.[chm]')) if 'tests' not in f.parts and 'gen' not in f.parts]
        self.assertGreater(sum(len(replaced(f.read_text(errors='replace'))) for f in files), 1000, 'the macros have other names now: this test reads nothing')
        self.assertEqual(doubled(files), {})

    def test_a_macro_of_its_own_counts(self):
        a = '#define SHOP(m, id) SCREEN(m, "x", id)\n#define SCREEN(m, w, id) \\\n  HLE_FORCE(m, w, int, id, void) { return 0; }\nSHOP("_Za", h1) SHOP("_Zb", h2) // SHOP("_Zc", h3)\nHLE_FORCE("_Za", "y", int, h4, void) {}\n'
        self.assertEqual(sorted(replaced(a)), ['_Za', '_Za', '_Zb'])


if __name__ == '__main__': unittest.main()
