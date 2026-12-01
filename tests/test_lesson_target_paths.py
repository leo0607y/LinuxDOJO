# Copyright (c) 2026 leo0607y
"""Changing directory does not change the files named by an exercise."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from engine import guided


class LessonTargetPathsTests(unittest.TestCase):
    def attempt(self, lesson_id, lines):
        step = next(step for mode in guided.GUIDED_MODES for step in guided.lessons(mode)
                    if step['id'] == lesson_id)
        with tempfile.TemporaryDirectory() as work:
            terminal = guided.Terminal(Path(work) / 'session', {})
            guided.prepare_step(terminal, step, fresh=True)
            accepted = False
            for line in lines:
                result = terminal.execute(line)
                before = deepcopy(terminal.progress)
                accepted = guided.accepted(line, result, step, terminal)
                self.assertEqual(before, terminal.progress, 'checking must preserve learner position and state')
            return accepted

    def test_delete_from_inside_target_directory(self):
        self.assertTrue(self.attempt('adv-38', ['cd logs', 'rm old-*.log']))
        self.assertFalse(self.attempt('adv-38', ['cd logs', 'rm current.log']))

    def test_extract_after_entering_destination(self):
        self.assertTrue(self.attempt('ex-archive_find-12', ['cd restore', 'tar -xf ../backup.tar.gz']))
        self.assertFalse(self.attempt('ex-archive_find-12', ['mkdir elsewhere', 'cd elsewhere', 'tar -xf ../backup.tar.gz']))

    def test_content_and_script_goals_keep_the_original_target(self):
        self.assertTrue(self.attempt('ex-network-11', ['mkdir inspect', 'cd inspect',
                             'curl -s http://app.test:8080/health > ../health.txt']))
        self.assertFalse(self.attempt('ex-network-11', ['mkdir inspect', 'cd inspect',
                              'curl -s http://app.test:8080/health > health.txt']))
        step = next(step for step in guided.lessons('expert') if step['id'] == 'ex-scripting-01')
        self.assertTrue(self.attempt('ex-scripting-01', [step['command'], 'cd ..']))

    def test_owner_and_mode_goals_accept_work_from_another_directory(self):
        self.assertTrue(self.attempt('ex-users-24', ['mkdir inspect', 'cd inspect',
                             'sudo chgrp developers ../report.txt']))
        self.assertTrue(self.attempt('ex-users-20', ['mkdir inspect', 'cd inspect',
                             'chmod 600 ../secrets.txt']))
        self.assertFalse(self.attempt('ex-users-20', ['mkdir inspect', 'cd inspect',
                              'echo wrong > secrets.txt', 'chmod 600 secrets.txt']))

    def test_file_metadata_answer_can_include_additional_files(self):
        self.assertTrue(self.attempt('basic-14', ['stat archive.txt']))
        self.assertTrue(self.attempt('basic-14', ['ls -l archive.txt .']))
        self.assertTrue(self.attempt('ex-users-16', ['stat report.txt notes.txt']))
        self.assertTrue(self.attempt('ex-users-16', ['stat notes.txt report.txt']))
        self.assertFalse(self.attempt('ex-users-16', ['stat notes.txt']))

    def test_identical_listing_text_from_another_directory_does_not_confirm_target(self):
        self.assertFalse(self.attempt('basic-19', ['mkdir wrong',
                              'cp notes/memo.txt wrong/memo.txt', 'ls wrong']))
        self.assertFalse(self.attempt('basic-17', ['mkdir wrong',
                              'cp script.sh wrong/script.sh', 'chmod 744 wrong/script.sh',
                              'ls -l wrong/script.sh']))

    def test_listing_before_permission_change_does_not_confirm_the_new_permissions(self):
        from engine import readiness
        with tempfile.TemporaryDirectory() as work:
            terminal = guided.Terminal(Path(work) / 'session', {})
            guided.prepare_step(terminal, {'files': {'script.sh': 'echo hi\n'},
                                         'modes': {'script.sh': 0o644}}, fresh=True)
            terminal.execute('ls -l script.sh')
            old_event = terminal.progress['command_events'][-1]
            terminal.execute('chmod 744 script.sh')
            self.assertFalse(readiness._event_matches(terminal, old_event,
                                                     'ls -l script.sh', 'dojo-local'))
            terminal.execute('ls -l script.sh')
            new_event = terminal.progress['command_events'][-1]
            self.assertTrue(readiness._event_matches(terminal, new_event,
                                                    'ls -l script.sh', 'dojo-local'))

    def test_git_goals_still_check_the_exercise_repository_after_leaving_it(self):
        self.assertTrue(self.attempt('ex-git-11', ['git add hello.txt', 'cd ..']))
        self.assertTrue(self.attempt('ex-git-14', ['mkdir nested', 'cd nested',
                             'git add ../a.txt ../b.txt ../c.txt']))
        self.assertFalse(self.attempt('ex-git-11', ['mkdir nested', 'cd nested',
                              'git init', 'echo wrong > hello.txt', 'git add hello.txt']))


if __name__ == '__main__':
    unittest.main()
