# Copyright (c) 2026 leo0607y
"""同じ場所を指す別の書き方（./ ~/ 末尾の /）と、sudo が必要な課題の文面を確かめる。"""
import shlex
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine import guided
from curriculum.beginner_lessons import LESSONS


def find(lesson_id):
    return next(s for items in LESSONS.values() for s in items if s["id"] == lesson_id)


def attempt(lesson_id, lines):
    step = find(lesson_id)
    with tempfile.TemporaryDirectory() as work:
        terminal = guided.Terminal(Path(work) / "s", {})
        guided.prepare_step(terminal, step, fresh=True)
        ok = False
        for line in lines:
            result = terminal.execute(line)
            ok = guided.accepted(line, result, step, terminal)
        return ok


class AlternativeAnswersTest(unittest.TestCase):
    def test_all_shell_lessons_allow_a_followup_in_the_same_line(self):
        checked = 0
        with tempfile.TemporaryDirectory() as work:
            for mode in ("intro", "basic", "advanced", "expert"):
                for step in guided.lessons(mode):
                    if step.get("editor") or step["command"].split()[0] in ("vim", "vi", "ssh", "yes", "no", "exit"):
                        continue
                    terminal = guided.Terminal(Path(work) / step["id"], {})
                    guided.prepare_step(terminal, step, fresh=True)
                    line = step["command"] + "; pwd"
                    result = terminal.execute(line)
                    with self.subTest(lesson=step["id"]):
                        self.assertTrue(guided.accepted(line, result, step, terminal), result.output)
                    checked += 1
        self.assertGreater(checked, 300)

    def test_compound_answers_and_followup_checks(self):
        for lesson_id, line in (("intro-08", "mkdir practice && ls"),
                                ("intro-05", "ls; cat welcome.txt; pwd"),
                                ("intro-05", "cat welcome.txt&&pwd"),
                                ("basic-06", "cat < memo.txt"),
                                ("basic-06", "head -n 100 memo.txt"),
                                ("basic-06", "sed -n '1,100p' memo.txt"),
                                ("basic-13", "cat memo.txt | wc -l"),
                                ("adv-12", "awk -F, '{print $2}' users.csv"),
                                ("adv-06", "head -n 3 access.log"),
                                ("adv-07", "grep -c 404 access.log"),
                                ("adv-09", "sort -u names.txt")):
            with self.subTest(lesson=lesson_id, command=line):
                self.assertTrue(attempt(lesson_id, [line]))

    def test_skipped_commands_wrong_output_and_missing_method_are_rejected(self):
        for lesson_id, line in (("intro-05", "false && cat welcome.txt"),
                                ("intro-05", "echo LinuxDOJOへようこそ！"),
                                ("basic-06", "head -n 0 memo.txt"),
                                ("adv-09", "sort names.txt")):
            with self.subTest(lesson=lesson_id, command=line):
                self.assertFalse(attempt(lesson_id, [line]))

    def test_result_based_alternative_does_not_change_progress_or_files(self):
        from copy import deepcopy
        step = find("adv-09")
        with tempfile.TemporaryDirectory() as work:
            terminal = guided.Terminal(Path(work) / "s", {})
            guided.prepare_step(terminal, step, fresh=True)
            result = terminal.execute("sort -u names.txt")
            before = deepcopy(terminal.progress)
            files = {p: p.read_bytes() for p in terminal.root.rglob('*') if p.is_file()}
            self.assertTrue(guided.accepted("sort -u names.txt", result, step, terminal))
            self.assertEqual(before, terminal.progress)
            self.assertEqual(files, {p: p.read_bytes() for p in files})

    def test_same_place_spellings_are_accepted(self):
        for lesson_id, line in [("intro-05", "cat ./welcome.txt"), ("intro-05", "cat ~/welcome.txt"),
                                ("basic-06", "cat ./memo.txt"), ("basic-12", "grep Linux ./memo.txt"),
                                ("ex-archive_find-01", "find ./logs -name '*.log'"),
                                ("ex-archive_find-02", "find data/ -type f"),
                                ("ex-archive_find-10", "find ./logs -maxdepth 1 -type f")]:
            self.assertTrue(attempt(lesson_id, [line]), (lesson_id, line))

    def test_pattern_and_other_place_are_not_confused(self):
        self.assertFalse(attempt("basic-12", ["grep ./Linux memo.txt"]))
        self.assertFalse(attempt("basic-06", ["cat /home/learner/memo.txt"]))

    def test_tilde_is_the_practice_home(self):
        with tempfile.TemporaryDirectory() as work:
            terminal = guided.Terminal(Path(work) / "s", {})
            terminal.execute("echo hi > memo.txt")
            self.assertEqual(terminal.execute("cat ~/memo.txt").output.strip(), "hi")

    def test_lessons_needing_sudo_say_so(self):
        for lesson_id in ("ex-network-18", "ex-network-20", "ex-users-41", "ex-users-43"):
            self.assertIn("管理者権限", find(lesson_id)["task"])

    def test_wrong_sudo_use_gets_a_pointer(self):
        def note(lesson_id, line):
            step = find(lesson_id)
            with tempfile.TemporaryDirectory() as work:
                terminal = guided.Terminal(Path(work) / "s", {})
                guided.prepare_step(terminal, step, fresh=True)
                result = terminal.execute(line)
                self.assertFalse(guided.accepted(line, result, step, terminal))
                return guided.rejection_note(line, result, step)
        self.assertIn("sudo を付けずに", note("intro-20", "sudo apt update"))
        self.assertIn("sudo を付けずに", note("ex-users-23", "sudo chgrp developers report.txt"))
        self.assertIn("sudo を付けて", note("ex-network-20", "ufw delete allow 8080/tcp"))

class AptGetInstallTest(unittest.TestCase):
    def test_apt_get_install_is_accepted_like_apt(self):
        import pathlib, tempfile
        from engine import guided
        from curriculum.beginner_lessons import LESSONS
        old = guided.Terminal.VIRTUAL_MODES
        self.addCleanup(setattr, guided.Terminal, "VIRTUAL_MODES", old)
        guided.Terminal.VIRTUAL_MODES = True
        for mode, i, pkg in (("intro", 21, "tree"), ("basic", 21, "tree"), ("basic", 51, "vim")):
            step = LESSONS[mode][i]
            for line in (f"sudo apt-get install {pkg}", f"sudo apt-get install -y {pkg}"):
                t = guided.Terminal(pathlib.Path(tempfile.mkdtemp()) / "w", {})
                guided.prepare_step(t, step, fresh=True)
                r = t.execute(line)
                self.assertTrue(guided.accepted(line, r, step, t), (step["id"], line, r.output))



if __name__ == "__main__":
    unittest.main()
