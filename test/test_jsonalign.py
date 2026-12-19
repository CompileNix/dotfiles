"""Tests for jsonalign. Run from the repo root: python3 -B -m unittest test/test_jsonalign.py"""

import importlib.machinery
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "home", "dotfiles_bin", "jsonalign")
sys.dont_write_bytecode = True  # keep __pycache__ out of home/dotfiles_bin (install.py would link it)
_loader = importlib.machinery.SourceFileLoader("jsonalign", TOOL)
_spec = importlib.util.spec_from_loader("jsonalign", _loader)
ja = importlib.util.module_from_spec(_spec)
_loader.exec_module(ja)


def fmt(text, **kw):
    return ja.format_text(text, ja.Formatter(**kw))


class Style(unittest.TestCase):
    def test_small_object_collapses_and_keys_align(self):
        out = fmt('{"name":"x","limit":{"context":1,"output":2},"variants":[%s]}'
                  % ",".join('{"id":"%s","settings":{"effort":"%s"}}' % (i, i.lower())
                             for i in ["None", "Low", "Medium", "xHigh", "Max"]))
        self.assertIn('  "name":  "x",\n', out)
        self.assertIn('  "limit": { "context": 1, "output": 2 },\n', out)
        self.assertIn('    { "id": "None",   "settings": { "effort": "none"   } },\n', out)
        self.assertIn('    { "id": "Medium", "settings": { "effort": "medium" } },\n', out)

    def test_table_columns_and_closing_braces_align(self):
        out = fmt('[{"a":"*","b":"deny"},{"a":"compilenix","b":"allow"}]')
        self.assertEqual(out, '[\n'
                              '  { "a": "*",          "b": "deny"  },\n'
                              '  { "a": "compilenix", "b": "allow" }\n'
                              ']\n')

    def test_missing_keys_leave_gaps(self):
        out = fmt('[{"a":1,"b":2,"c":3},{"a":10,"c":30}]')
        self.assertIn('  { "a": 1,  "b": 2, "c": 3  },\n', out)
        self.assertIn('  { "a": 10,         "c": 30 }\n', out)

    def test_number_grid_right_aligned(self):
        out = fmt(json.dumps(list(range(0, 1000, 7))))
        lines = out.splitlines()[1:-1]
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(l) <= 120 for l in lines))
        self.assertTrue(lines[0].startswith("    0,   7,"))

    def test_blank_lines_split_alignment_groups(self):
        out = fmt('{"a":1,"longer_key":{"x":"%s"},"b":2}' % ("y" * 100))
        self.assertIn('  "a": 1,\n\n  "longer_key": {\n', out)
        self.assertIn('  },\n\n  "b": 2\n', out)

    def test_sibling_consistency(self):
        out = fmt('{"p1":{"s":{"url":"%s"}},"p2":{"s":{"url":"short"}}}' % ("u" * 100))
        self.assertIn('"s": {\n      "url": "short"\n', out)

    def test_root_always_expands(self):
        self.assertEqual(fmt('{"a":1}'), '{\n  "a": 1\n}\n')
        self.assertEqual(fmt('[]'), '[]\n')
        self.assertEqual(fmt('"s"'), '"s"\n')

    def test_wide_characters_align(self):
        out = fmt('[{"n":"日本","v":1},{"n":"abcd","v":2}]')
        self.assertIn('{ "n": "日本", "v": 1 }', out)
        self.assertIn('{ "n": "abcd", "v": 2 }', out)


class Lossless(unittest.TestCase):
    def test_numbers_duplicates_order_preserved(self):
        out = fmt('{"z":1.10,"a":1E+3,"big":123456789012345678901234567890,"d":1,"d":2}')
        for token in ['1.10', '1E+3', '123456789012345678901234567890', '"d":   1', '"d":   2']:
            self.assertIn(token, out)
        self.assertLess(out.index('"z"'), out.index('"a"'))

    def test_random_documents_roundtrip_and_idempotent(self):
        rnd = random.Random(1234)

        def gen(d=0):
            r = rnd.random()
            if d > 4 or r < 0.35:
                return rnd.choice([rnd.randint(-10**6, 10**6), rnd.random() * 100, True, False, None,
                                   "".join(rnd.choice("abcäö日 \"\\\n") for _ in range(rnd.randint(0, 30)))])
            if r < 0.65:
                return [gen(d + 1) for _ in range(rnd.randint(0, 8))]
            keys = rnd.sample(["id", "name", "value", "x", "a_longer_key", "settings", "日本"], rnd.randint(0, 6))
            return {k: gen(d + 1) for k in keys}

        for _ in range(300):
            doc = json.dumps(gen())
            once = fmt(doc)
            self.assertEqual(json.loads(once), json.loads(doc))
            self.assertEqual(fmt(once), once)


def py_view(v):
    """Our parse tree in the shape py_loads() produces, strings decoded."""
    if isinstance(v, ja.Obj):
        return ("obj", tuple((json.loads(k.raw), py_view(x)) for k, x in v))
    if isinstance(v, list):
        return [py_view(x) for x in v]
    if isinstance(v, ja.Str):
        return v.value()
    if isinstance(v, ja.Num):
        return ("num", v.raw)
    return v


def py_loads(text):
    num = lambda s: ("num", s)
    return json.loads(text, object_pairs_hook=lambda p: ("obj", tuple(p)),
                      parse_float=num, parse_int=num, parse_constant=num)


class Parser(unittest.TestCase):
    VALID = ['0', '-0', '1.5e-3', '-1E+10', '123456789012345678901234567890', 'NaN', 'Infinity',
             '-Infinity', 'true', 'false', 'null', '""', '"\\u00e9\\/\\b\\f\\n\\r\\t\\"\\\\"',
             '"\\ud800"', '"日本 é \x7f"', ' \t\r\n[ ]\n', '{}', '{"a":{"b":[1,{"c":null}]}}',
             '{"a":1,"a":2}', '[1,"2",[3],{"4":5}]']
    INVALID = ['', ' ', '[1,]', '{"a":1,}', '01', '1.', '.5', '+1', '-', '1e', '-NaN', 'tru',
               '"\x01"', '"\\q"', '"\\u12"', '"abc', '[1 2]', '{"a" 1}', '{1:2}', '1 2', '[',
               '{"a":1', "'a'", '\u00a0[]', '[1,,2]']

    def test_valid_matches_python_json(self):
        for text in self.VALID:
            with self.subTest(text=text):
                self.assertEqual(py_view(ja.parse(text)), py_loads(text))

    def test_invalid_rejected_like_python_json(self):
        for text in self.INVALID:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    py_loads(text)
                with self.assertRaises(ja.ParseError):
                    ja.parse(text)

    def test_error_position(self):
        with self.assertRaises(ja.ParseError) as cm:
            ja.parse('{\n  "a": 1\n  "b": 2\n}')
        self.assertEqual((cm.exception.lineno, cm.exception.colno), (3, 3))

    def test_comments_detected_anywhere(self):
        for text in ['// c\n{}', '{"a": 1 /* c */}', '[1, // c\n2]', '{} // end', '{"a": /*x*/ 1}']:
            with self.subTest(text=text):
                with self.assertRaises(ja.CommentError):
                    ja.parse(text)
        self.assertEqual(py_view(ja.parse('{"url": "http://x/*y*/"}')),
                         ("obj", (("url", "http://x/*y*/"),)))


class Escapes(unittest.TestCase):
    DOC = '{"caf\\u00e9": "a\\/b \\u0041 日本 \\ud83d\\ude00", "lone": "\\ud800"}'

    def test_preserved_by_default(self):
        out = fmt(self.DOC)
        self.assertIn('"caf\\u00e9": "a\\/b \\u0041 日本 \\ud83d\\ude00",', out)
        self.assertIn('"lone":', out)
        self.assertIn('"\\ud800"', out)

    def test_unescape(self):
        out = fmt(self.DOC, strings="unescape")
        self.assertIn('"café": "a/b A 日本 😀"', out)
        self.assertIn('"\\ud800"', out)  # a lone surrogate can only stay escaped
        out.encode("utf-8")

    def test_ascii(self):
        out = fmt(self.DOC, strings="ascii")
        self.assertTrue(out.isascii())
        self.assertIn('"caf\\u00e9": "a/b A \\u65e5\\u672c \\ud83d\\ude00"', out)

    def test_alignment_uses_text_as_written(self):
        out = fmt('[{"n":"\\u00e9","v":1},{"n":"abcdef","v":2}]')
        self.assertIn('{ "n": "\\u00e9", "v": 1 }', out)
        self.assertIn('{ "n": "abcdef", "v": 2 }', out)


class Cli(unittest.TestCase):
    def run_tool(self, *args, stdin=""):
        return subprocess.run([sys.executable, TOOL, *args], input=stdin, capture_output=True, text=True)

    def test_check_and_in_place(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.json")
            with open(p, "w") as f:
                f.write('{"a":1}')
            self.assertEqual(self.run_tool("-c", p).returncode, 1)
            self.assertEqual(self.run_tool("-i", p).returncode, 0)
            self.assertEqual(self.run_tool("-c", p).returncode, 0)

    def test_in_place_keeps_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            real, link = os.path.join(d, "real.json"), os.path.join(d, "link.json")
            with open(real, "w") as f:
                f.write('{"a":1}')
            os.symlink(real, link)
            self.run_tool("-i", link)
            self.assertTrue(os.path.islink(link))
            with open(real) as f:
                self.assertEqual(f.read(), '{\n  "a": 1\n}\n')

    def test_invalid_input_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            with open(p, "w") as f:
                f.write('{"a": 1, // comment\n}')
            r = self.run_tool("-i", p)
            self.assertEqual(r.returncode, 2)
            self.assertIn("line 1, column 10: comment found", r.stderr)
            self.assertIn("deliberate choice", r.stderr)
            with open(p) as f:
                self.assertEqual(f.read(), '{"a": 1, // comment\n}')

    def test_comment_note_printed_once(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [os.path.join(d, n) for n in ("a.jsonc", "b.json")]
            for p in paths:
                with open(p, "w") as f:
                    f.write("// c\n{}")
            r = self.run_tool("-c", *paths)
        self.assertEqual(r.stderr.count("comment found"), 2)
        self.assertEqual(r.stderr.count("deliberate choice"), 1)

    def test_plain_syntax_error_has_no_comment_note(self):
        r = self.run_tool(stdin="[1,]")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("comment", r.stderr)


if __name__ == "__main__":
    unittest.main()
