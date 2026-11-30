# Copyright (c) 2026 leo0607y
"""教材データを書くための部品。lesson() と、結果の状態で判定する goal の部品。

goal の引数は engine.guided.Terminal。
"""


from contextlib import contextmanager
from functools import wraps


@contextmanager
def lesson_context(terminal):
    """Resolve task targets from the lesson start, while preserving the learner position."""
    context = terminal.progress.get("_lesson_cwd", {})
    saved = {key: terminal.progress[key] for key in context}
    try:
        terminal.progress.update(context)
        yield
    finally:
        terminal.progress.update(saved)


def lesson_path(terminal, name):
    with lesson_context(terminal):
        return terminal.path(name)


def at_lesson_start(check):
    @wraps(check)
    def anchored(terminal):
        with lesson_context(terminal):
            return check(terminal)
    return anchored


def lesson(key, title, explanation, task, command, success, **extra):
    """command は代表的な入力例。accept に別の正解例、goal に結果の判定を書ける。

    goal がある課題は、書き方ではなく「目的の状態になったか」で判定する。
    """
    return dict(id=key, title=title, explanation=explanation, task=task,
                command=command, success=success, **extra)


# ---- 結果の状態で判定するための小さな部品（引数は guided.Terminal）
def is_dir(name):
    return lambda t: lesson_path(t, name).is_dir()


def is_file(name):
    return lambda t: lesson_path(t, name).is_file()


def absent(name):
    return lambda t: not lesson_path(t, name).exists()


def content(name, text):
    return lambda t: lesson_path(t, name).read_text(encoding="utf-8") == text


def cwd_is(value):
    return lambda t: t.cwd == value


def executable(name):
    return lambda t: bool(t.mode_of(lesson_path(t, name)) & 0o100)


def has_package(name):
    return lambda t: name in t.progress["packages"]


def editor(predicate=lambda e: True):
    return lambda t: bool(t.progress.get("editor")) and predicate(t.progress["editor"])


def editor_closed(t):
    return not t.progress.get("editor")


def all_of(*goals):
    return lambda t: all(goal(t) for goal in goals)


def path_inventory(name, expected):
    """Path listings have no implicit sorting requirement; ./ and absolute paths are equivalent."""
    import posixpath
    def normalize(value):
        return posixpath.normpath(value if value.startswith('/') else '/home/learner/' + value)
    wanted = {normalize(value) for value in expected}
    def check(terminal):
        rows = lesson_path(terminal, name).read_text(encoding='utf-8').splitlines()
        found = [normalize(value.strip()) for value in rows if value.strip()]
        return len(found) == len(wanted) and set(found) == wanted
    return check


def count_ranking(expected, name=None):
    """Compare counts and descending order, without fixing padding or equal-count tie order."""
    def rows(text):
        values = []
        for line in text.splitlines():
            fields = line.split()
            if len(fields) != 2 or not fields[0].isdigit():
                return None
            values.append((int(fields[0]), fields[1]))
        return values
    wanted = rows(expected)
    def valid(text):
        actual = rows(text)
        return (actual is not None and len(actual) == len(wanted) and sorted(actual) == sorted(wanted)
                and all(actual[i][0] >= actual[i + 1][0] for i in range(len(actual) - 1)))
    def check(terminal):
        if name is not None:
            return valid(lesson_path(terminal, name).read_text(encoding='utf-8'))
        from engine.guided import read_only
        return any(result.code == 0 and read_only(command) and valid(result.output)
                   for command, result, _ in getattr(terminal, 'last_execution', []))
    return check


LS_VIEW = ["ls -a", "ls -l", "ls -la", "ls -al", "ls ."]
