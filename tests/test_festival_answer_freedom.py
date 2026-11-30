# Copyright (c) 2026 leo0607y
"""課題の目的を満たす、作者が登録した手順以外の解き方も受け付ける。"""
from pathlib import Path
import re
import shlex
import tempfile
import unittest
from engine import readiness


def alternative_routes(scenario):
    """出力・権限を保つ独立した解法と、複数コマンド入力を作る。"""
    original = list(scenario['solution'])
    candidates = []
    if scenario['id'] == 'ready-05':
        candidates.append(('apt_get_install', ['sudo apt-get update', 'sudo apt-get install -y tree', 'tree']))
    if scenario['id'] == 'ready-06':
        candidates.append(('verify_with_head', [line.replace('cat ', 'head -n 100 ') if line.startswith('cat ') else line for line in original]))
    if scenario['id'] == 'ready-07':
        candidates.append(('explicit_search_inputs', ["grep -l '探す対象の資料です' records/other.txt records/target.txt > found.txt"]))
    for style in ('copy_with_cat', 'write_with_printf', 'symbolic_permissions', 'filter_with_awk', 'unique_with_sort'):
        result = []
        changed = False
        for line in original:
            replacement = line
            if style == 'copy_with_cat':
                m = re.fullmatch(r'cp ([\w./-]+) ([\w./-]+)', line)
                if m and m[1] in scenario.get('files', {}) and '.' in Path(m[2]).name:
                    replacement = 'cat ' + m[1] + ' > ' + m[2]
            elif style == 'write_with_printf' and '$' not in line and '`' not in line and '\n' not in line:
                m = re.fullmatch(r'echo (.+?)\s+(>>?)\s+([\w./-]+)', line)
                if m:
                    try:
                        value = ' '.join(shlex.split(m[1]))
                        replacement = "printf '%s\\n' " + shlex.quote(value) + ' ' + m[2] + ' ' + m[3]
                    except ValueError:
                        pass
            elif style == 'symbolic_permissions':
                m = re.fullmatch(r'chmod ([0-7]{3}) (.+)', line)
                if m:
                    values = []
                    for who, digit in zip('ugo', m[1]):
                        n = int(digit)
                        values.append(who + '=' + ''.join(letter for bit, letter in ((4,'r'),(2,'w'),(1,'x')) if n & bit))
                    replacement = 'chmod ' + ','.join(values) + ' ' + m[2]
            elif style == 'filter_with_awk':
                m = re.fullmatch(r'grep (ERROR|WARN|DEBUG) ([\w./-]+)\s*(>+\s*[\w./-]+)?', line)
                if m:
                    replacement = "awk '/" + m[1] + "/' " + m[2] + (' ' + m[3] if m[3] else '')
            elif style == 'unique_with_sort':
                replacement = re.sub(r'sort ([\w./-]+) \| uniq(?=\s*(?:>|$))', r'sort -u \1', line)
            changed |= replacement != line
            result.append(replacement)
        if changed and result not in [steps for _, steps in candidates]:
            candidates.append((style, result))
    # エディタ・SSH確認は対話状態をまたぐので、単純な一括入力の対象から外す。
    if len(original) > 1 and not any(re.match(r'^(?:sudo )?(?:vim|vi|ssh)(?:\s|$)', line) or line in ('yes','no','esc') for line in original):
        candidates.append(('compound_shell_input', ['; '.join(original)]))
    return candidates


class FestivalAnswerFreedomTests(unittest.TestCase):
    def test_report_count_padding_is_free_but_headings_and_counts_are_checked(self):
        selected = {'fes-logs-20', 'fes-logs-23', 'fes-logs-24'}
        with tempfile.TemporaryDirectory() as work:
            for scenario in readiness.scenarios():
                if scenario['id'] not in selected:
                    continue
                terminal = readiness.prepare(scenario, Path(work))
                for line in scenario['solution']:
                    terminal.execute(line)
                name = next(iter(scenario['expected_count_files']))
                path = terminal.path(name)
                original = path.read_text()
                unpadded = '\n'.join(line.lstrip() if re.match(r'\s*\d', line) else line for line in original.splitlines()) + '\n'
                path.write_text(unpadded)
                self.assertTrue(readiness.check(scenario, terminal)[0], scenario['id'])
                path.write_text(unpadded.replace('==', 'changed', 1))
                self.assertFalse(readiness.check(scenario, terminal)[0], '見出しの変更を通さない')
                path.write_text(re.sub(r'(?m)^(\d+)', '999', unpadded, count=1))
                self.assertFalse(readiness.check(scenario, terminal)[0], '件数の誤りを通さない')

    def test_independent_equivalent_routes(self):
        checked = 0
        with tempfile.TemporaryDirectory() as work:
            for scenario in readiness.scenarios():
                for label, steps in alternative_routes(scenario):
                    with self.subTest(scenario=scenario['id'], route=label):
                        terminal = readiness.prepare(scenario, Path(work))
                        for line in steps:
                            result = terminal.execute(line)
                            # 宣言済みの失敗体験は元の課題と同じ扱いにする。
                            expected = scenario.get('expected_codes', {}).get(line, 0)
                            if label != 'compound_shell_input':
                                self.assertEqual(result.code, expected, result.output)
                        good, detail = readiness.check(scenario, terminal)
                        self.assertTrue(good, detail)
                        checked += 1
        self.assertGreater(checked, 100)


if __name__ == '__main__':
    unittest.main()
