# Copyright (c) 2026 leo0607y
"""Small, explicit printf subset for authoring scripts without running a shell.

The supported format is %s\\n. The format is repeated for all arguments,
as with the real printf command. Source text is always treated as data.
"""
from engine.commands import command
from engine.guided import Result, TrainingError


@command("printf")
def printf(terminal, rest, stdin=None, admin=False):
    if not rest:
        raise TrainingError("printf の後ろに書式と表示する値を書きます。例: printf '%s\\n' hello")
    format_string, *values = rest
    if format_string == "" and not values:
        return Result()
    if format_string != "%s\\n":
        raise TrainingError("この模擬ターミナルの printf は書式 %s\\n に対応します。"
                            "表示する本文は書式と分けて引数に渡してください。")
    separator = "\n"
    output = "".join(value + separator for value in (values or [""]))
    # Training command outputs omit one terminal newline; redirect/pipeline handling restores it.
    if output.endswith("\n"):
        output = output[:-1]
    return Result(output)


@command("test")
def test_condition(terminal, rest, stdin=None, admin=False):
    if len(rest) == 3 and rest[1] in ("-eq", "-ne", "-lt", "-le", "-gt", "-ge"):
        try:
            left, right = int(rest[0]), int(rest[2])
        except ValueError:
            return Result("test: integer expression expected", 2)
        checks = {"-eq": left == right, "-ne": left != right, "-lt": left < right,
                  "-le": left <= right, "-gt": left > right, "-ge": left >= right}
        return Result(code=0 if checks[rest[1]] else 1)
    return Result("test: この模擬端末では整数の比較に対応します。", 2)
