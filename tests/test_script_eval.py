# Copyright (c) 2026 leo0607y
"""Script exercises use bounded virtual behavior, rather than one source spelling."""
from pathlib import Path
import tempfile
import unittest

from curriculum.units.scripting import LESSONS
from engine.script_eval import check_behavior, evaluate, UnsupportedScript


ALTERNATIVES = {
    1: 'echo ready',
    2: 'printf "%s\\n" "${1}"',
    3: 'if test -n "$1"; then printf "%s\\n" "$1"; else echo guest; fi',
    4: 'for value; do printf "%s\\n" "$value"; done',
    5: '[ "$#" -eq 1 ] || exit 2; printf "%s\\n" "$1"',
    6: 'if test -f "$1"; then echo found; else echo missing; fi',
    7: 'test -d "$1" || exit 1; echo ready',
    8: 'test -s "$1"',
    9: 'echo "usage: check FILE" >&2; exit 2',
    10: 'false; result=$?; echo finished; exit "$result"',
    11: 'grep -q ERROR "$1" && echo alert || echo no-match-or-error',
    12: 'for entry in *.log; do [ -f "$entry" ] && printf "%s\\n" "$entry"; done; true',
    13: 'cat "$1"',
    14: 'printf "%d\\n" "$#"',
    15: 'set -o nounset; printf "%s\\n" "${1:-guest}"',
    16: 'temporary=$(mktemp) || exit 1; trap \'rm -f -- "$temporary"\' 0; echo ready',
    17: '[ "$#" -eq 1 ] || exit 2; test -f "$1" || exit 1; grep ERROR "$1"; result=$?; [ "$result" -le 1 ] && exit 0; exit "$result"',
}


class ScriptBehaviorTests(unittest.TestCase):
    def test_every_script_reference_and_independent_alternative(self):
        for index, step in enumerate(LESSONS[:17], 1):
            with self.subTest(lesson=step['id']):
                self.assertEqual(check_behavior(step['source'], step['script_behavior']), (True, ''))
                alternate = '#!/bin/bash\n' + ALTERNATIVES[index] + '\n'
                self.assertEqual(check_behavior(alternate, step['script_behavior']), (True, ''))

    def test_wrong_results_and_missing_safety_conditions_are_rejected(self):
        cases = [(2, 'echo fixed'), (3, 'printf "%s\\n" "$1"'),
                 (4, 'printf "%s\\n" "$*"'), (5, 'printf "%s\\n" "$1"'),
                 (9, 'echo "usage: check FILE"; exit 2'), (10, 'false; echo finished'),
                 (12, 'printf "%s\\n" *.log'), (13, 'while read line; do echo "$line"; done < "$1"'),
                 (15, 'printf "%s\\n" "${1:-guest}"'), (16, 'temporary=$(mktemp); echo ready')]
        for index, body in cases:
            with self.subTest(lesson=index):
                ok, reason = check_behavior('#!/bin/bash\n' + body, LESSONS[index-1]['script_behavior'])
                self.assertFalse(ok)
                self.assertTrue(reason)

    def test_virtual_files_are_not_host_files(self):
        result = evaluate('cat /etc/passwd')
        self.assertNotEqual(result['code'], 0)
        self.assertEqual(result['output'], '')
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / 'never-created'
            source = f'#!/bin/bash\nvalue=$(touch {target})\necho ready\n'
            ok, reason = check_behavior(source, LESSONS[0]['script_behavior'])
            self.assertFalse(ok)
            self.assertIn('未対応', reason)
            self.assertFalse(target.exists())

    def test_limits_and_unsupported_syntax_have_clear_reasons(self):
        ok, reason = check_behavior('#!/bin/bash\nwhile true; do :; done\n', LESSONS[0]['script_behavior'])
        self.assertFalse(ok)
        self.assertIn('評価上限', reason)
        ok, reason = check_behavior('#!/bin/bash\npython3 -c "print(1)"\n', LESSONS[0]['script_behavior'])
        self.assertFalse(ok)
        self.assertIn('未対応', reason)
        ok, reason = check_behavior('echo ready\n', LESSONS[0]['script_behavior'])
        self.assertFalse(ok)
        self.assertIn('shebang', reason)

    def test_read_preserves_spaces_and_backslashes_and_input_is_unchanged(self):
        content = '  first  \nback\\slash\n* literal\n'
        result = evaluate(LESSONS[12]['source'], {'args': ['space file.txt'], 'files': {'space file.txt': content}})
        self.assertEqual(result['output'], content)
        self.assertEqual(result['files']['space file.txt'], content)


if __name__ == '__main__':
    unittest.main()
