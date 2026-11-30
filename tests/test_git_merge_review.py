# Copyright (c) 2026 leo0607y
"""A merge-refusal exercise accepts its diagnostic, not only its example spelling."""
from pathlib import Path
import tempfile
import unittest

from engine import guided


class MergeRefusalReviewTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='dojo-merge-refusal-')
        self.addCleanup(self.directory.cleanup)
        self.terminal = guided.Terminal(Path(self.directory.name) / 'session', {})
        self.step = next(step for step in guided.lessons('expert') if step['id'] == 'ex-git-33')
        guided.prepare_step(self.terminal, self.step, fresh=True)

    def accepted(self, line):
        result = self.terminal.execute(line)
        return guided.accepted(line, result, self.step, self.terminal)

    def test_explicit_fast_forward_options_reach_the_stated_refusal(self):
        self.assertFalse(guided.goal_met(self.step, self.terminal))
        for line in ('git merge feature', 'git merge --ff-only feature', 'git merge --ff feature',
                     'git merge feature --ff-only'):
            with self.subTest(command=line):
                guided.prepare_step(self.terminal, self.step, fresh=True)
                self.assertTrue(self.accepted(line))

    def test_other_errors_or_printed_diagnostics_do_not_substitute_for_the_merge(self):
        for line in ('git merge missing', 'git merge --ff-only main', 'git unknown',
                     'echo "fatal: Not possible to fast-forward, aborting."'):
            with self.subTest(command=line):
                guided.prepare_step(self.terminal, self.step, fresh=True)
                self.assertFalse(self.accepted(line))

    def test_refusal_then_another_read_keeps_the_actual_attempt(self):
        self.assertTrue(self.accepted('git merge --ff-only feature; pwd'))


if __name__ == '__main__':
    unittest.main()
