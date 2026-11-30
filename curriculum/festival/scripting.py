# Copyright (c) 2026 leo0607y
"""スクリプトの動作・権限・確認操作を、独立した仮想環境で検証する総合課題。"""
from curriculum.units.scripting import LESSONS, write_command

PACK_TITLE = "自動化スクリプトの準備"


def _scenario(number, title, source_step, brief, explanation):
    name, source = source_step["source_file"], source_step["source"]
    create = write_command(name, source)
    alternate = source.replace('status', 'search_result') if number == 1 else source.replace('item', 'argument')
    solution = [create, "chmod 755 " + name, "cat " + name]
    return {
        "id": f"fes-scripting-{number:02d}", "level": 3, "title": title,
        "brief": brief + "\n複数の通常入力・空白入り引数・異常入力で、仮想実行した結果を確認します。"
                 "変数名や書き方は自由ですが、出力と終了コードは指定した動作に合わせてください。本物のBashでの確認は実践 Stage 6 でも行えます。",
        "files": {name: "#!/bin/bash\n# TODO\n"},
        "modes": {name: 0o644},
        "expected_files": {}, "expected_scripts": {name: source_step['script_behavior']},
        "script_behavior": source_step['script_behavior'], "source": source,
        "expected_modes": {name: 0o755},
        "checks_commands": ["cat " + name],
        "solution": solution,
        "alt_solutions": [[create, "chmod u=rwx,go=rx " + name, "cat " + name],
                          [write_command(name, alternate), "chmod 755 " + name, "cat " + name]],
        "traps": [["chmod 755 " + name, "cat " + name],
                  [create, "cat " + name],
                  [create, "chmod 755 " + name]],
        "hints": [*[hint for hint in source_step['hints'] if not hint.startswith('入力例:')],
                  "本文を保存するには、printfの書式に %s\\n を使い、本文の各行を引用符で囲んだ引数として並べ、出力をファイルへ保存する方法があります。",
                  "入力の検証、通常処理、失敗時の扱いを先に整理し、保存してから権限と内容を確認します。",
                  "達人モードのスクリプト作成を組み合わせます。保存後に chmod で所有者を rwx、グループと他の人を rx にし、cat で読み直します。",
                  "入力例: " + " → ".join(solution)],
        "explanation": explanation + " 保存したコードの文字列ではなく、確認ケースでの出力と終了コードを比較します。Stage 6では本物のBashでも確かめられます。",
        "practice": ["6-1", "6-2"],
    }


SCENARIOS = [
    _scenario(1, "ログ報告スクリプトをレビューできる状態にする", LESSONS[16],
              "report.sh を作成してください。先頭はBash用のshebangにします。"
              "引数が1個でなければ2、指定先が通常ファイルでなければ1で終了します。"
              "ERRORを含む行を元の順序で表示します。検索結果が0件なら正常終了とします。"
              "検索処理自体の終了コードが1より大きければその値で終了し、それ以外は0で終了してください。"
              "権限を755にし、保存後の本文を読んで確認してください。",
              "引数の誤り、存在しないファイル、検索結果0件、検索処理の失敗を整理したスクリプトです。"),
    _scenario(2, "空白入り引数を壊さない処理を用意する", LESSONS[3],
              "arguments.sh を作成してください。先頭はBash用のshebangにします。"
              "受け取った全引数を、1引数につき1行ずつ順番に表示します。引数がなければ何も表示しません。"
              "引数内の空白・ワイルドカード文字・空文字列を変更せず扱ってください。"
              "権限を755にし、保存後の本文を読んで確認してください。",
              "引数ごとの区切りを保つことで、空白やワイルドカード文字を含むファイル名も安全に渡せる形になります。"),
]
