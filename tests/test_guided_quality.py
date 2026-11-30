# Copyright (c) 2026 leo0607y
"""Problems state outcomes, and valid independent ways to reach them are accepted."""
from pathlib import Path
import tempfile
import unittest

from engine import guided
from curriculum.units.scripting import write_command
from tests.test_script_eval import ALTERNATIVES


class GuidedQualityTests(unittest.TestCase):
    def attempt(self, lesson_id, lines):
        step = next(step for mode in guided.GUIDED_MODES for step in guided.lessons(mode) if step['id'] == lesson_id)
        with tempfile.TemporaryDirectory() as work:
            terminal = guided.Terminal(Path(work)/'practice', {})
            guided.prepare_step(terminal, step, fresh=True)
            for line in lines:
                result = terminal.execute(line)
                accepted = guided.accepted(line, result, step, terminal)
            return accepted

    def test_empty_file_copy_and_permissions_match_the_stated_requirements(self):
        self.assertTrue(self.attempt('basic-04', ["printf '' > memo.txt"]))
        self.assertFalse(self.attempt('basic-04', ['echo not-empty > memo.txt']))
        self.assertTrue(self.attempt('basic-09', ['cat memo.txt > memo.bak']))
        self.assertFalse(self.attempt('basic-09', ['mv memo.txt memo.bak']))
        self.assertTrue(self.attempt('basic-16', ['chmod 744 script.sh']))
        self.assertFalse(self.attempt('basic-16', ['chmod 100 script.sh']))

    def test_find_and_saved_inventory_do_not_require_a_particular_option_or_path_spelling(self):
        for lesson_id, line in (
            ('ex-archive_find-01', "find /home/learner/logs -name '*.log'"),
            ('ex-archive_find-03', 'find data -size +1024c -type f'),
            ('ex-archive_find-05', 'find ./logs -type f | sort -r > inventory.txt'),
            ('ex-archive_find-10', 'find logs -type f -maxdepth 1'),
        ):
            with self.subTest(lesson=lesson_id):
                self.assertTrue(self.attempt(lesson_id, [line]))
        self.assertFalse(self.attempt('ex-archive_find-01', ['find logs -type f']))
        self.assertFalse(self.attempt('ex-archive_find-05', ['echo logs/a.log > inventory.txt']))

    def test_rankings_accept_different_padding(self):
        self.assertTrue(self.attempt('adv-15', ["awk '{c[$1]++} END {for (k in c) print c[k], k}' access.log | sort -rn | head -n 3 > top.txt"]))
        self.assertFalse(self.attempt('adv-15', ['echo wrong > top.txt']))

    def test_all_scripts_accept_independent_behavior_equivalent_sources(self):
        for number, body in ALTERNATIVES.items():
            with self.subTest(script=number):
                name = next(step['source_file'] for step in guided.lessons('expert') if step['id'] == f'ex-scripting-{number:02d}')
                command = write_command(name, '#!/bin/bash\n' + body + '\n')
                self.assertTrue(self.attempt(f'ex-scripting-{number:02d}', [command]))

    def test_failure_exercises_accept_equivalent_commands_and_reject_unrelated_errors(self):
        for lesson_id, command in (
            ('intro-20', 'apt-get update'),
            ('intro-21', 'sudo apt-get update'),
            ('basic-31', 'test 1 -eq 2'),
            ('basic-60', ':quit'),
            ('ex-services-34', 'crontab /home/learner/badcron'),
            ('ex-services-34', 'cat badcron | crontab -'),
        ):
            with self.subTest(lesson=lesson_id, command=command):
                self.assertTrue(self.attempt(lesson_id, [command]))
        self.assertFalse(self.attempt('basic-31', ['test wrong -eq 2']))
        self.assertFalse(self.attempt('ex-services-34', ['crontab missing']))

    def test_listing_checks_accept_broader_detail_and_moving_into_the_target_directory(self):
        for lesson_id, lines in (
            ('basic-17', ['ls -l']),
            ('basic-17', ['ls -al .']),
            ('basic-17', ['ls -l | cat']),
            ('basic-17', ['ls -l | grep script.sh']),
            ('basic-17', ['ls -l .']),
            ('basic-17', ['stat script.sh']),
            ('basic-17', ['stat ./script.sh']),
            ('basic-17', ['stat -c %A script.sh']),
            ('basic-17', ['stat -c %a script.sh']),
            ('basic-14', ['ls -lh /home/learner/notes']),
            ('basic-19', ['cd notes', 'ls']),
            ('basic-19', ['cd notes; ls -l']),
            ('basic-19', ['cd notes && ls -a']),
            ('adv-39', ['cd logs; ls -l']),
            ('intro-06', ['ls -al']),
        ):
            with self.subTest(lesson=lesson_id, lines=lines):
                self.assertTrue(self.attempt(lesson_id, lines))
        self.assertFalse(self.attempt('basic-17', ['ls']))
        self.assertFalse(self.attempt('basic-17', ['ls -l welcome.txt']))
        self.assertFalse(self.attempt('basic-17', ['ls -l | grep welcome.txt']))
        self.assertFalse(self.attempt('basic-17', ['stat wrong/script.sh']))
        self.assertFalse(self.attempt('basic-17', ['stat -c %a wrong/script.sh']))
        self.assertFalse(self.attempt('basic-17', ['chmod u-x script.sh', 'stat -c %A script.sh']))
        self.assertFalse(self.attempt('basic-19', ['ls']))
        self.assertFalse(self.attempt('basic-19', ['mkdir wrong; cp notes/memo.txt wrong/memo.txt; ls wrong']))
        self.assertFalse(self.attempt('basic-17', ['mkdir wrong; cp script.sh wrong/script.sh; chmod 744 wrong/script.sh; ls -l wrong/script.sh']))
        self.assertFalse(self.attempt('intro-06', ['rm .memo; ls']))
        self.assertFalse(self.attempt('adv-01', ['ls']))
        self.assertFalse(self.attempt('intro-06', ['ls -l']))
        self.assertFalse(self.attempt('intro-04', ['mkdir empty; cd empty; ls']))

    def test_query_output_accepts_other_readers_and_display_pipelines(self):
        for lesson_id, line in (
            ('basic-26', 'ls --help'),
            ('adv-35', 'kill -TERM 845'),
            ('ex-users-05', 'who | cat'),
            ('ex-users-06', 'w | cat'),
            ('ex-users-28', 'getfacl report.txt | cat'),
            ('ex-users-29', 'umask | cat'),
            ('ex-users-30', 'umask -S | cat'),
            ('ex-users-49', 'sudo visudo -c | cat'),
            ('ex-services-31', 'crontab -l | cat'),
            ('ex-network-13', 'curl http://app.test/ | cat'),
        ):
            with self.subTest(lesson=lesson_id, line=line):
                self.assertTrue(self.attempt(lesson_id, [line]))

    def test_japanese_format_instructions_keep_the_meaningful_spaces(self):
        expert = {step['id']: step for step in guided.lessons('expert')}
        for lesson_id, phrase in [('ex-textproc-12', 'コード 件数'), ('ex-textproc-23', '名 姓'), ('ex-textproc-35', '件数 パス')]:
            self.assertIn(phrase, expert[lesson_id]['task'])


if __name__ == '__main__': unittest.main()
