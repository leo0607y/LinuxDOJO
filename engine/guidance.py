# Copyright (c) 2026 leo0607y
"""Helpers for keeping complete solutions in the explicit answer flow."""
import re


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
    """問題固有の助言を段階表示する。模範解答から手順は生成しない。"""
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
    seed_width = max(1, (len(seeds) + 2) // 3)
    for start in range(0, len(seeds), seed_width):
        add("\n".join(seeds[start:start + seed_width]))

    add("作業フォルダ内の資料で、対象・必要な値・保存先を確認します。")
    add("実行や編集の前に、条件に合う対象を選べているかを確かめます。")
    add("最後に、作成物や表示結果が課題のクリア条件を満たすか確認します。")
    return result
