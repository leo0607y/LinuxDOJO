# Copyright (c) 2026 leo0607y
"""Helpers for keeping complete solutions in the explicit answer flow."""
import re
import shlex


def _plain(text):
    text = str(text or "").replace("`", "").replace("→", " ").replace("'", "").replace('"', "")
    text = re.sub(r"^入力例[^:\n]*:\s*", "", text.strip())
    return " ".join(text.split())


def contains_full_solution(hint, solutions):
    """Return true when a hint is just a wrapped or formatted full solution."""
    candidate = _plain(hint)
    if not candidate:
        return False
    for solution in solutions:
        expected = [_plain(line) for line in str(solution).splitlines() if line.strip()]
        position = 0
        for line in expected:
            # Partial commands are useful advice; the entire ordered sequence is the answer.
            match = re.search(r"(?<![A-Za-z0-9_./-])" + re.escape(line) + r"(?![A-Za-z0-9_./-])", candidate[position:])
            if not match:
                break
            position += match.end()
        else:
            if expected:
                return True
    return False


def advice_only(hints, solutions):
    return [hint for hint in hints if str(hint).strip() and not contains_full_solution(hint, solutions)]


def staged_hints(hints, solutions, objective="", context=None):
    """問題固有の助言に、実際の入力例を分解した組み立ての手がかりを加える。"""
    solutions = [str(s) for s in solutions if s]
    seeds = advice_only(hints, solutions)
    # A solution-only legacy field is not permission to turn the answer into hints.
    if not seeds:
        return []
    if not objective:
        return list(dict.fromkeys(seeds))
    result = []

    def add(text):
        if text and text not in result and not contains_full_solution(text, solutions):
            result.append(text)

    if objective:
        add("最初に達成条件を整理します。\n" + str(objective))
    script_task = bool((context or {}).get("script_behavior"))
    seed_width = max(1, (len(seeds) + (6 if script_task else 2)) // (7 if script_task else 3))
    for start in range(0, len(seeds), seed_width):
        add("\n".join(seeds[start:start + seed_width]))

    if script_task:
        return result

    # 最初の例を分解する。完成した行を写させず、各操作の道具・指定・接続を順に示す。
    sample = (context or {}).get("source") if (context or {}).get("script_behavior") else (solutions[0] if solutions else "")
    shell_sample = re.sub(r"<<[A-Za-z_][A-Za-z0-9_]*>>", "VALUE", sample)
    if ("$(" in shell_sample or "`" in shell_sample or "<<" in shell_sample
            or re.search(r"(?m)^\s*(?:vim|vi)\s+", shell_sample)):
        # shlex is not a nested shell/Python or interactive-editor parser. Use the authored task-specific
        # progression instead of inventing command names from embedded programs.
        return result
    operations = []
    heredoc = None
    for line in sample.splitlines():
        if heredoc:
            if line.strip() == heredoc:
                heredoc = None
            continue
        try:
            # Mission placeholders are values, not shell heredoc/redirection syntax.
            line = re.sub(r"<<([A-Za-z_][A-Za-z0-9_]*)>>", r"__DOJO_VALUE_\1__", line)
            lexer = shlex.shlex(line, posix=True, punctuation_chars="|;&<>")
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        if "<<" in tokens:
            position = tokens.index("<<")
            heredoc = tokens[position + 1].lstrip("-") if position + 1 < len(tokens) else None
            tokens = tokens[:position]
        tokens = [re.sub(r"__DOJO_VALUE_([A-Za-z_][A-Za-z0-9_]*)__", r"<<\1>>", word) for word in tokens]
        current = []
        for word in tokens + [";"]:
            if word in ("|", "&&", "||", ";"):
                if current:
                    operations.append((current, word))
                current = []
            else:
                current.append(word)

    operation_hints = []
    for number, (words, connector) in enumerate(operations, 1):
        details = []
        def detail(text):
            if text and not contains_full_solution(text, solutions):
                details.append(text)
        if not words:
            continue
        if words[0] in ("if", "then", "else", "fi", "do", "done", "for", "while", "case", "esac", "{", "}"):
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
            name = words[0].partition("=")[0]
            detail(f"値を後で使うため、変数「{name}」へ保存します。代入の = の前後には空白を入れません。")
            if details: operation_hints.append("\n".join(details))
            continue
        admin = words[0] == "sudo"
        if admin:
            words = words[1:]
        if not words:
            continue
        tool, *args = words
        # 1語だけが答えの問題でも、最後のヒントから綴りを組み立てられるようにする。
        spelling = " → ".join("「" + letter + "」" for letter in tool) if len(tool) > 1 else f"文字コード U+{ord(tool):04X}"
        detail(f"操作{number}で使えるコマンド・キーの綴り: {spelling}。" +
            ("この操作は管理者権限で実行します。" if admin else ""))
        options, operands, destinations = [], [], []
        index = 0
        while index < len(args):
            value = args[index]
            if value in (">", ">>", "<", "<<") and index + 1 < len(args):
                kind = {">": "上書き保存", ">>": "追記保存", "<": "入力元", "<<": "複数行入力の終端"}[value]
                destinations.append(kind + ":「" + args[index + 1] + "」")
                index += 2
                continue
            (options if value.startswith("-") else operands).append(value)
            index += 1
        if options:
            detail(f"操作{number}のオプション: " + "、".join("「" + value + "」" for value in options) +
                "。値を取るオプションは、その値と組にして指定します。")
        if operands:
            detail(f"操作{number}で指定する値・対象（順番に）: " + "、".join("「" + value + "」" for value in operands) + "。")
        if destinations:
            detail(f"操作{number}の入出力: " + "、".join(destinations) + "。")
        if not args:
            detail(f"操作{number}には引数やオプションは不要です。綴りを組み立てたコマンド・キーだけを入力します。")
        if connector == "|":
            detail(f"操作{number}の表示結果を、パイプ記号（|）で次の操作の入力へ渡します。途中ではファイルへ保存しません。")
        elif connector == "&&":
            detail(f"操作{number}が成功した場合だけ次を実行するには、条件付き実行の記号（&&）を使えます。")
        elif connector == "||":
            detail(f"操作{number}が失敗した場合の処理は、条件付き実行の記号（||）の後ろへ書けます。")
        if details:
            operation_hints.append("\n".join(details))
    # Preserve all actionable details, but reveal them in at most four coherent batches.
    width = max(1, (len(operation_hints) + 3) // 4)
    for start in range(0, len(operation_hints), width):
        add("\n\n".join(operation_hints[start:start + width]))
    return result
