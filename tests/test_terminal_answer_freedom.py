# Copyright (c) 2026 leo0607y
"""実践課題のコマンド案は、同じ意味の長短オプション・順序でも達成になる。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from engine import runner
from engine.command_spec import command_equivalent, declared_shell_options, plan_commands
from tests.practice_answer_variants import INDEPENDENT


class CommandMeaningTest(unittest.TestCase):
    def test_plan_sequences_keep_quoted_semicolons_and_reject_incomplete_commands(self):
        self.assertEqual(plan_commands("mkdir --parents /mnt/x && mount /dev/x /mnt/x"),
                         ['mkdir --parents /mnt/x', 'mount /dev/x /mnt/x'])
        self.assertEqual(plan_commands("sed 's/a/b/;s/c/d/' file; echo done"),
                         ["sed 's/a/b/;s/c/d/' file", 'echo done'])
        for text in ('mkdir -p /mnt/x &&', '; mount /dev/x /mnt/x', 'a;;b'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                plan_commands(text)

    def test_same_settings_accept_long_flags_attached_values_and_privilege_prefix(self):
        for candidate, expected in (
            ('modprobe -vn net_driver', 'modprobe --dry-run --verbose net_driver'),
            ('chage --warndays=7 --mindays 1 --maxdays 90 alice', 'chage -M 90 -m 1 -W 7 alice'),
            ('sudo /usr/bin/chage -W7 -m1 -M090 alice', 'chage -M 90 -m 1 -W 7 alice'),
            ('setfacl --modify=mask::xrw /srv/project', 'setfacl -m m::rwx /srv/project'),
            ('sudo setcap cap_net_bind_service=pe /usr/local/bin/web', 'setcap cap_net_bind_service+ep /usr/local/bin/web'),
            ('certbot --cert-name app.test renew --dry-run', 'certbot renew --dry-run --cert-name app.test'),
            ('flatpak --user override --nofilesystem host org.dojo.App', 'flatpak override --user --nofilesystem=host org.dojo.App'),
        ):
            with self.subTest(candidate=candidate):
                self.assertTrue(command_equivalent(candidate, expected))

    def test_shell_options_support_long_names_sequences_and_disabling(self):
        self.assertEqual(declared_shell_options('set -euo pipefail'), {'e', 'u', 'pipefail'})
        self.assertEqual(declared_shell_options('set -o errexit; set -o nounset; set -o pipefail'), {'e', 'u', 'pipefail'})
        self.assertEqual(declared_shell_options('set -euo pipefail\nset +u'), {'e', 'pipefail'})
        self.assertEqual(declared_shell_options("echo 'set -euo pipefail'"), set())

    def test_changed_settings_extra_operations_and_other_targets_are_not_equivalent(self):
        for candidate in ('chage -M 9 -m 1 -W 7 alice', 'chage -M 90 -m 1 -W 7 bob',
                          'chage -M 90 -m 1 -W 7 alice; echo ok', '/tmp/chage -M 90 -m 1 -W 7 alice',
                          'chage -M 90 -m 1 -W 7 alice --root /tmp'):
            self.assertFalse(command_equivalent(candidate, 'chage -M 90 -m 1 -W 7 alice'))


class RealMissionAlternativesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='dojo-answer-freedom-')
        self.addCleanup(self.tmp.cleanup)
        work = Path(self.tmp.name) / 'workspace'
        for name, value in (('WORKSPACE', work), ('STATE', work / '.lq_state')):
            patcher = patch.object(runner, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def solve(self, mission_id):
        mission = runner.get_mission(mission_id)
        token = runner.new_token()
        self.addCleanup(runner.kill_session, token)
        ctx = runner.prepare(mission, token)
        script = mission.render(mission.solution, ctx.data)
        process = subprocess.run(['bash', '-c', script], cwd=ctx.work, env=runner.shell_env(mission, token),
                                 text=True, capture_output=True, timeout=40)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue(runner.run_check(mission, token)[0])
        return mission, token, ctx

    def test_random_start_order_never_matches_either_filename_listing(self):
        mission = runner.get_mission('14-2')
        for _ in range(40):
            token = runner.new_token()
            try:
                ctx = runner.prepare(mission, token)
                names = sorted(p.name for p in (ctx.work / 'units').iterdir())
                for order in (names, list(reversed(names))):
                    ctx.write('start_order.txt', '\n'.join(order) + '\n')
                    self.assertFalse(runner.run_check(mission, token)[0])
            finally:
                runner.kill_session(token)

    def test_memory_answer_is_recoverable_from_the_displayed_values(self):
        mission = runner.get_mission('28-10')
        for _ in range(80):
            token = runner.new_token()
            try:
                ctx = runner.prepare(mission, token)
                rows = [line.split() for line in ctx.read('cgtop.txt').splitlines()
                        if line.startswith('/system.slice/')]
                def memory(row):
                    value = row[3]
                    return float(value[:-1]) * (1024 if value.endswith('G') else 1)
                largest = max(rows, key=memory)[0].split('/')[-1]
                self.assertEqual(largest, ctx.data['top_mem'])
            finally:
                runner.kill_session(token)

    def test_independent_solutions_use_different_tools_and_same_required_outcomes(self):
        for mission_id, source in INDEPENDENT.items():
            with self.subTest(mission=mission_id):
                mission = runner.get_mission(mission_id)
                token = runner.new_token()
                try:
                    ctx = runner.prepare(mission, token)
                    body = mission.render(source, ctx.data)
                    with runner.STATE.joinpath('history').open('a') as stream:
                        stream.write(body + '\n')
                    script = ("submit() { printf '%s\\n' \"$*\" > \"$LQ_STATE/submitted\"; }\n"
                              + body + '\n'
                              + 'builtin pwd > "$LQ_STATE/cwd"\n/usr/bin/env -0 > "$LQ_STATE/env"\n')
                    script_file = runner.STATE / 'alternative.sh'
                    script_file.write_text(script)
                    process = subprocess.run(['bash', str(script_file)], cwd=ctx.work,
                                             env=runner.shell_env(mission, token), text=True,
                                             capture_output=True, timeout=40)
                    self.assertEqual(process.returncode, 0, process.stderr)
                    ok, message = runner.run_check(mission, token)
                    self.assertTrue(ok, message)
                finally:
                    runner.kill_session(token)

    def test_diagnosis_accepts_the_japanese_choices_shown_in_the_question(self):
        cases = {
            '11-1': {'partition': '/dev/vdb1', 'parent_disk': '/dev/vdb'},
            '11-3': {'resource': 'inode不足', 'cause': '多数の小さなファイル'},
            '11-5': {'next_check': '設定確認後に専用サービスを再起動'},
            '11-7': {'cause': '削除済みだがプロセスが開いたまま', 'action': '担当者とログ再オープンを調整',
                     'verify': ['df --human-readable', 'lsof +L1']},
        }
        for mission_id, changes in cases.items():
            with self.subTest(mission=mission_id):
                mission, token, ctx = self.solve(mission_id)
                report = json.loads(ctx.need_file('result.json'))
                report.update(changes)
                report['note'] = '採取記録から判断した根拠のメモ'
                ctx.write('result.json', json.dumps(report, ensure_ascii=False))
                self.assertTrue(runner.run_check(mission, token)[0])
                if mission_id == '11-3':
                    report['resource'] = '容量不足'
                    ctx.write('result.json', json.dumps(report, ensure_ascii=False))
                    self.assertFalse(runner.run_check(mission, token)[0])

    def test_acl_entry_order_and_short_names_do_not_change_permissions(self):
        mission, token, ctx = self.solve('12-7')
        for filename in ('work/report.acl', 'work/reports.default.acl'):
            lines = ctx.need_file(filename).splitlines()
            text = '\n'.join(reversed(lines))
            for long, short in (('default:', 'd:'), ('user:', 'u:'), ('group:', 'g:'), ('mask:', 'm:'), ('other:', 'o:')):
                text = text.replace(long, short)
            ctx.write(filename, '# same ACL, another textual representation\n' + text + '\n')
        self.assertTrue(runner.run_check(mission, token)[0])
        ctx.write('work/report.acl', ctx.need_file('work/report.acl').replace('m::r--', 'm::rw-'))
        self.assertFalse(runner.run_check(mission, token)[0])

    def test_logrotate_directive_order_and_spacing_are_not_an_answer_constraint(self):
        mission, token, ctx = self.solve('12-6')
        lines = ctx.need_file('work/logrotate.conf').splitlines()
        text = '\n# policy comment\n' + lines[0] + '\n'
        text += '\n'.join('  ' + '   '.join(line.split()) for line in reversed(lines[1:-1]))
        text += '\n' + lines[-1] + '\n'
        ctx.write('work/logrotate.conf', text)
        self.assertTrue(runner.run_check(mission, token)[0])
        ctx.write('work/logrotate.conf', text.replace('rotate   7', 'rotate   70'))
        self.assertFalse(runner.run_check(mission, token)[0])

    def test_module_plan_accepts_clustered_short_flags(self):
        mission, token, ctx = self.solve('19-12')
        ctx.write('modprobe.txt', f"modprobe -vn {ctx.data['mod']}\n")
        self.assertTrue(runner.run_check(mission, token)[0])
        ctx.write('modprobe.txt', f"modprobe -rv {ctx.data['mod']}\n")
        self.assertFalse(runner.run_check(mission, token)[0])

    def test_script_options_can_be_written_as_separate_long_options(self):
        for mission_id, filename in (('6-4', 'cleanup.sh'), ('24-8', 'safe.sh')):
            with self.subTest(mission=mission_id):
                mission, token, ctx = self.solve(mission_id)
                script = ctx.need_file(filename).replace('set -euo pipefail', 'set -o errexit; set -o nounset; set -o pipefail')
                ctx.write(filename, script, mode=0o755)
                self.assertTrue(runner.run_check(mission, token)[0])

    def test_storage_plan_allows_long_mkdir_option_and_quoted_paths(self):
        for mission_id in ('15-2', '15-3'):
            with self.subTest(mission=mission_id):
                mission, token, ctx = self.solve(mission_id)
                plan = ctx.need_file('plan.txt')
                plan = plan.replace('mkdir -p ', 'mkdir --parents ')
                plan = " && ".join(plan.strip().splitlines())
                ctx.write('plan.txt', plan)
                self.assertTrue(runner.run_check(mission, token)[0])

    def test_extglob_can_be_enabled_before_a_grouped_solution(self):
        mission = runner.get_mission('25-18')
        token = runner.new_token()
        self.addCleanup(runner.kill_session, token)
        ctx = runner.prepare(mission, token)
        script = 'shopt -s extglob\n{\n' + mission.render(mission.solution, ctx.data) + '\n}\n'
        runner.STATE.joinpath('history').write_text(script)
        process = subprocess.run(['bash', '-c', script], cwd=ctx.work, env=runner.shell_env(mission, token),
                                 text=True, capture_output=True, timeout=40)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue(runner.run_check(mission, token)[0])

    def test_chage_uses_the_meaning_of_each_option(self):
        mission, token, ctx = self.solve('16-11')
        report = json.loads(ctx.need_file('diagnosis.json'))
        report['chage_command'] = f"sudo chage --warndays=7 --maxdays {ctx.data['mx']} --mindays 1 {ctx.data['user']}"
        ctx.write('diagnosis.json', json.dumps(report))
        self.assertTrue(runner.run_check(mission, token)[0])
        report['chage_command'] = report['chage_command'].replace('--mindays 1', '--mindays 0')
        ctx.write('diagnosis.json', json.dumps(report))
        self.assertFalse(runner.run_check(mission, token)[0])

    def test_acl_and_capability_commands_allow_equivalent_forms(self):
        for mission_id in ('16-4', '16-7'):
            with self.subTest(mission=mission_id):
                mission, token, ctx = self.solve(mission_id)
                report = json.loads(ctx.need_file('diagnosis.json'))
                if mission_id == '16-4':
                    report['fix_command'] = f"sudo setfacl --modify=mask::rwx {ctx.data['dir']}"
                else:
                    report['setcap_command'] = f"sudo setcap cap_net_bind_service=pe {ctx.data['bin']}"
                ctx.write('diagnosis.json', json.dumps(report))
                self.assertTrue(runner.run_check(mission, token)[0])

    def test_certbot_plan_accepts_reordered_options(self):
        mission, token, ctx = self.solve('20-12')
        ctx.write('cmd.txt', f"certbot --cert-name={ctx.data['bad']} renew --dry-run\n")
        self.assertTrue(runner.run_check(mission, token)[0])
        ctx.write('cmd.txt', f"certbot --cert-name={ctx.data['bad']} renew\n")
        self.assertFalse(runner.run_check(mission, token)[0])

    def test_flatpak_plan_accepts_equivalent_option_position(self):
        mission, token, ctx = self.solve('18-6')
        report = json.loads(ctx.need_file('audit.json'))
        report['flatpak_fix'] = f"flatpak --user override --nofilesystem host {ctx.data['risky']}"
        ctx.write('audit.json', json.dumps(report))
        self.assertTrue(runner.run_check(mission, token)[0])


if __name__ == '__main__':
    unittest.main()
