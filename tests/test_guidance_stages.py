# Copyright (c) 2026 leo0607y
import unittest
from engine import guidance, runner, guided, readiness


class GuidanceStagesTest(unittest.TestCase):
    def test_generated_stages_stay_bounded_and_keep_actionable_details(self):
        for mission in runner.load_curriculum():
            hints = runner.hint_steps(mission)
            with self.subTest(mission=mission.id):
                self.assertLessEqual(len(hints), 8)
                self.assertGreaterEqual(len(hints), 2)
        for scenario in readiness.scenarios():
            self.assertLessEqual(len(readiness.advice_hints(scenario)), 8, scenario['id'])
        for mode in guided.GUIDED_MODES:
            for step in guided.lessons(mode):
                self.assertLessEqual(len(guided.guidance_hints(step)), 8, step['id'])

    def test_complex_embedded_programs_use_authored_hints(self):
        for mission_id in ('16-11', '11-1'):
            mission = runner.get_mission(mission_id)
            hints = runner.hint_steps(mission)
            self.assertTrue(hints)
            self.assertFalse(any('コマンド・キーの綴り' in hint for hint in hints), mission_id)
            self.assertFalse(any(guidance.contains_full_solution(hint, [mission.answer, mission.solution]) for hint in hints))

    def test_heredoc_and_placeholders_are_not_fake_command_names(self):
        hints = guidance.staged_hints(['値を確認する', '対象を選ぶ'], ['echo value <<word>>'], objective='値を表示する')
        text = '\n'.join(hints)
        self.assertNotIn('「w」 → 「o」 → 「r」 → 「d」', text)
        hints = guidance.staged_hints(['JSONを読み、指定項目を保存する'], ["python3 - <<'END'\nimport json\nprint('x')\nEND"], objective='JSONを加工する')
        self.assertFalse(any('コマンド・キーの綴り' in hint for hint in hints))

    def test_editor_text_is_not_parsed_as_shell_commands(self):
        scenario = next(s for s in readiness.scenarios() if s['id'] == 'fes-drills-39')
        hints = readiness.advice_hints(scenario)
        self.assertTrue(hints)
        self.assertFalse(any('コマンド・キーの綴り' in hint for hint in hints))
        self.assertIn('3. テストを書く', '\n'.join(hints))

    def test_audit_uses_full_solutions_instead_of_input_data_or_partial_steps(self):
        from tools.audit_lessons import leak, wrongs
        full = 'vim todo.txt\nG\no\n3. テストを書く\nesc\n:wq'
        self.assertIsNone(leak('最後に「3. テストを書く」を追加します。', [full]))
        full = 'wpctl status\nsystemctl --user restart pipewire-pulse\npactl info'
        self.assertIsNone(leak('復旧後は pactl info で確認できます。', [full]))
        self.assertIsNotNone(leak(full, [full]))
        self.assertIsNotNone(leak('入力例: grep ERROR app.log', ['grep ERROR app.log']))
        bad = [command for _, command in wrongs('ls -l script.sh')]
        self.assertNotIn('ls -l', bad)
        self.assertIn('ls -l __dojo_wrong_target__', bad)

    def test_partial_sequence_is_advice_but_the_complete_sequence_is_not(self):
        full='mkdir handover\ncp memo.txt handover/memo.txt'
        self.assertFalse(guidance.contains_full_solution('まず mkdir handover で保存先を作ります。', [full]))
        self.assertTrue(guidance.contains_full_solution('まず mkdir handover を実行し、次に cp memo.txt handover/memo.txt を実行します。', [full]))
        self.assertEqual(guidance.staged_hints(['入力例: '+full], [full], objective='保存する'), [])

    def test_generated_hints_do_not_disclose_answer_tokens(self):
        full = 'grep -E "ERROR|WARN" app.log > findings.txt'
        hints = guidance.staged_hints(
            ['入力資料から必要な行を探します。'], [full], objective='障害の記録をまとめる')
        text = '\n'.join(hints)
        for answer_token in ('grep', '-E', 'ERROR|WARN', 'app.log', 'findings.txt'):
            self.assertNotIn(answer_token, text)
        self.assertIn('対象・必要な値・保存先', text)


if __name__ == '__main__': unittest.main()
