# Copyright (c) 2026 leo0607y
"""基本操作を組み合わせて解く総合復習。実践ミッションとは別枠で進捗を保存する。"""
from pathlib import Path
from collections import Counter
import posixpath
import re
import shlex
import shutil
from pathlib import PurePosixPath

from engine import guided, runner, save, ui
from engine.guidance import advice_only, staged_hints


def scenarios():
    """総合復習の8課題と、課題まつりの全パックの課題。"""
    from curriculum.readiness import SCENARIOS
    from curriculum.festival import packs
    return SCENARIOS + [scenario for _, _, items in packs() for scenario in items]


def prepare(scenario, root, progress=None):
    directory = Path(root) / scenario["id"]
    if directory.is_symlink():
        raise guided.TrainingError("復習フォルダにシンボリックリンクは使えません。")
    if directory.exists():
        shutil.rmtree(directory)
    state = progress if progress is not None else {}
    state.clear()
    terminal = guided.Terminal(directory, state)
    guided.prepare_step(terminal, {**scenario, "cwd": scenario.get("cwd", "."), "remote": False,
                                  "files": scenario["files"], "remote_files": scenario["remote_files"],
                                  "packages": scenario.get("initial_packages", []),
                                  "apt_updated": scenario.get("apt_updated", False),
                                  "processes": scenario.get("processes", []), "env": scenario.get("env", {}),
                                  "modes": scenario.get("modes", {})})
    return terminal


def _ordered(terminal, steps):
    """steps（文字列か候補のリスト）が、成功したコマンドの中でこの順番に現れたか。"""
    events = [e for e in terminal.progress.get("command_events", []) if e["code"] == 0 and e["host"] == "dojo-local"]
    position = 0
    for step in steps:
        options = [step] if isinstance(step, str) else step
        while position < len(events):
            event = events[position]
            position += 1
            if any(_event_matches(terminal, event, option, "dojo-local", historical=True) for option in options):
                break
        else:
            return False
    return True


def _ran(terminal, alternatives, host):
    """確認用のコマンドを、成功する形で実行したか。alternatives は1つの文字列か候補のリスト。"""
    options = [alternatives] if isinstance(alternatives, str) else alternatives
    for event in terminal.progress.get("command_events", []):
        if event["code"] != 0 or event["host"] != host:
            continue
        if any(_event_matches(terminal, event, option, host, historical=True) for option in options):
            return True
    return False


def _event_matches(terminal, event, example, host, historical=False):
    """確認した時の結果で別解を認める。未実行の確認を現在の状態だけで代用しない。"""
    progress = dict(terminal.progress)
    try:
        terminal.progress.update(event.get("context", {}))
        terminal.progress["remote"] = host == "training-server"
        origin = terminal.progress.get("_lesson_cwd", {})
        same_origin = all(terminal.progress.get(key) == value for key, value in origin.items() if key != "remote")
        # These schemas also ask for observations *before* repair/deletion.
        # Such an observation proves what was inspected then, not the final state.
        if ((historical or not guided.read_only(example))
                and (same_origin or not guided.read_only(example))
                and guided.matches(event["line"], {"command": example}, terminal)):
            return True
    finally:
        terminal.progress.clear()
        terminal.progress.update(progress)
    if not event.get("output_digest") or not guided.read_only(event["line"]):
        return False
    context = {**terminal.progress.get("_lesson_cwd", {"cwd": ".", "remote_cwd": "."}),
               "remote": host == "training-server"}
    words = guided.shell_words(example)
    if (words and words[0] == "ls"
            and all(not w.startswith("-") or set(w[1:]) <= set("alh") for w in words[1:])):
        return guided.listing_satisfies(terminal, event.get("listing"), example, context, historical=historical)
    result = guided.probe_read(terminal, example, context)
    if result is None or result.code != event["code"] or not result.output:
        return False
    if guided.output_digest(result.output) == event["output_digest"]:
        return True
    words = guided.shell_words(guided.split_pipes(example)[-1])
    return bool(words and words[0] == "wc" and guided.count_output(result.output) is not None
                and guided.count_output(result.output) == event.get("output_counts"))


def _count_lines(text):
    groups = []
    for line in text.splitlines():
        # `wc -l file` and several course tools may print a bare number.
        # Labels remain part of the comparison when present, but are optional.
        match = re.fullmatch(r"\s*(\d+)(?:\s+(.+?))?\s*", line)
        if not match:
            # Summary reports can contain a fixed heading before count rows.
            # Preserve headings exactly while still normalizing numeric rows.
            groups.append(("literal", line))
            continue
        number, label = int(match[1]), match[2] or ""
        if groups and len(groups[-1]) == 3 and groups[-1][0] == "count" and groups[-1][1] == number:
            groups[-1][2][label] += 1
        else:
            groups.append(("count", number, Counter([label])))
    return groups


def _numbered_lines(text):
    lines = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(\d+)(?::|\t| +)(.*)", line)
        if not match:
            return None
        lines.append((int(match[1]), match[2]))
    return lines


def _path_lines(text, cwd="."):
    """Normalize path-list rows relative to the learner home, preserving row order."""
    result = []
    for line in text.splitlines():
        if not line:
            return None
        path = PurePosixPath(line)
        if path.is_absolute():
            try:
                normalized = path.relative_to("/home/learner").as_posix()
            except ValueError:
                return None
        else:
            normalized = posixpath.normpath(posixpath.join(cwd, line))
        if normalized in ("", ".", "..") or normalized.startswith("../") or normalized.startswith("/"):
            return None
        result.append(normalized)
    return result


def check(scenario, terminal):
    try:
        if terminal.progress.get("editor"):
            return False, "vim がまだ開いています。:wq で保存して閉じてから check しましょう。"
        from engine import commands
        problem = commands.check(scenario, terminal)
        if problem:
            return problem
        if scenario["require_disconnected"] and terminal.progress["remote"]:
            return False, "まだ接続先にいます。exit で手元へ戻りましょう。"
        for name, content in scenario["expected_files"].items():
            path = terminal._side_path("/home/learner/" + name, False)
            if not path.is_file():
                return False, f"{name} がありません。目的文の保存先を確認しましょう。"
            if path.read_text(encoding="utf-8") != content:
                return False, f"{name} の内容が要件と違います。cat で確認しましょう。"
        for key, normalize, detail in (
                ("expected_unordered_files", lambda text: Counter(text.splitlines()), "必要な行と件数"),
                ("expected_count_files", _count_lines, "件数・対象・件数順"),
                ("expected_numbered_files", _numbered_lines, "行番号と行の内容")):
            for name, content in scenario.get(key, {}).items():
                path = terminal._side_path("/home/learner/" + name, False)
                if not path.is_file():
                    return False, f"{name} がありません。保存先を確認しましょう。"
                actual, expected = normalize(path.read_text(encoding="utf-8")), normalize(content)
                if expected is None or actual != expected:
                    return False, f"{name} の{detail}が条件と違います。"
        for name, content in scenario.get("expected_path_files", {}).items():
            path = terminal._side_path("/home/learner/" + name, False)
            if not path.is_file():
                return False, f"{name} がありません。保存先を確認しましょう。"
            cwd = scenario.get("cwd", ".")
            actual_rows = _path_lines(path.read_text(encoding="utf-8"), cwd)
            expected_rows = _path_lines(content, cwd)
            actual = Counter(actual_rows) if actual_rows is not None else None
            expected = Counter(expected_rows) if expected_rows is not None else None
            if expected is None or actual != expected:
                return False, f"{name} のパス一覧が条件と違います。対象・順序・保存先を確認しましょう。"
        for name, behavior in scenario.get("expected_scripts", {}).items():
            from engine.script_eval import check_behavior
            path = terminal._side_path("/home/learner/" + name, False)
            if not path.is_file():
                return False, f"{name} がありません。"
            good, reason = check_behavior(path.read_text(encoding="utf-8"), behavior)
            if not good:
                return False, f"{name}: {reason}"
        for name, count in scenario["min_lines"].items():
            path = terminal._side_path("/home/learner/" + name, False)
            if not path.is_file():
                return False, f"{name} がありません。目的文の保存先を確認しましょう。"
            if len([x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]) < count:
                return False, f"{name} の内容が足りません。{count}行以上書きましょう。"
        for name, mode in scenario["expected_modes"].items():
            if terminal.mode_of(terminal._side_path("/home/learner/" + name, False)) != mode:
                return False, f"{name} の権限が要件と違います。ls -l と chmod を確認しましょう。"
        for name in scenario["absent"]:
            if terminal._side_path("/home/learner/" + name, False).exists():
                return False, f"{name} がまだ残っています。削除対象を確認しましょう。"
        for package in scenario["packages"]:
            if package not in terminal.progress["packages"]:
                return False, f"{package} がまだ追加されていません。情報一覧の更新と本体追加は別の操作です。"
        for package in scenario.get("packages_absent", []):
            if package in terminal.progress["packages"]:
                return False, f"{package} がまだ入っています。不要なソフトは apt remove で取り除きます。"
        for name, content in scenario.get("remote_expected_files", {}).items():
            path = terminal._side_path("/home/learner/" + name, True)
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                return False, f"サーバー側の {name} が要件と違います。ssh で入って確かめましょう。"
        for name in scenario.get("remote_absent", []):
            if terminal._side_path("/home/learner/" + name, True).exists():
                return False, f"サーバー側の {name} がまだ残っています。"
        for name, value in scenario["expected_env"].items():
            # value が None なら「その環境変数が残っていないこと」を確かめる。
            if terminal.progress["env"].get(name) != value:
                if value is None:
                    return False, f"環境変数 {name} がまだ残っています。unset で消しましょう。"
                return False, f"環境変数 {name} が要件と違います。export と env で確認しましょう。"
        running = [p["cmd"] for p in terminal.progress["processes"]]
        for name in scenario["process_gone"]:
            if any(name in cmd for cmd in running):
                return False, f"{name} がまだ動いています。ps aux で確かめましょう。"
        for name in scenario["process_kept"]:
            if not any(name in cmd for cmd in running):
                return False, f"止めてはいけない {name} まで止まっています。reset でやり直しましょう。"
        for command in scenario["checks_commands"]:
            host = "training-server" if scenario["id"] == "ready-06" and command in ("hostname", "cat server-note.txt") else "dojo-local"
            if not _ran(terminal, command, host):
                return False, "目的文にある作業後の確認がまだです。接続先や結果を確かめましょう。"
        for command in scenario.get("checks_remote_commands", []):
            if not _ran(terminal, command, "training-server"):
                return False, "接続先での確認がまだです。ssh で入ってから確かめましょう。"
        if scenario.get("ordered_commands") and not _ordered(terminal, scenario["ordered_commands"]):
            return False, "手順の順番が要件と違います。何を先にするべきか、目的文をもう一度読みましょう。"
        return True, "目的に合う状態にできました。"
    except (OSError, ValueError, guided.TrainingError):
        return False, "ファイルの場所や種類を確認しましょう。reset で課題を最初から復元できます。"


def record_result(scenario, assisted):
    d = save.load()
    progress = d["learning"].setdefault("readiness", {"completed": {}, "sessions": {}})
    completed = progress.setdefault("completed", {})
    old = completed.get(scenario["id"])
    if old is None or not assisted:
        completed[scenario["id"]] = {"assisted": bool(assisted)}
    save.finish_review(d, "festival", scenario["id"], assisted=assisted)
    save.store(d)


def persist(scenario, terminal, assisted, *, answer_viewed=False):
    d = save.load()
    progress = d["learning"].setdefault("readiness", {"completed": {}, "sessions": {}})
    progress["active"] = scenario["id"]
    progress.setdefault("sessions", {})[scenario["id"]] = {"terminal": terminal.progress, "assisted": assisted}
    if answer_viewed:
        save.mark_review(d, "festival", scenario["id"])
    save.store(d)


def advice_hints(scenario):
    """全文の手本を含むヒントを除き、部分的な助言だけを返す。"""
    solution = scenario.get("solution", [])
    complete = "\n".join(solution) if isinstance(solution, list) else solution
    return staged_hints(scenario.get("hints", []), [complete], objective=scenario.get("brief", ""), context=scenario)


def play(scenario):
    root = runner.WORKSPACE / "learning_readiness"
    d = save.load()
    previous = d["learning"].get("readiness", {}).get("sessions", {}).get(scenario["id"])
    if previous and (root / scenario["id"]).is_dir():
        terminal = guided.Terminal(root / scenario["id"], previous["terminal"])
        assisted = previous["assisted"]
    else:
        terminal = prepare(scenario, root)
        assisted = False
    hint_level = 0
    header = [scenario["title"], scenario["brief"], "",
              "目的に合わせて複数のコマンドを組み合わせ、check で判定します。",
              "ヒントなしでできるか試してみましょう。hint / answer も使えます。",
              "模擬環境なので実際の PC やサーバーは操作しません。",
              "mission: 目的再表示 / hint: ヒント / answer: 手順 / reset: やり直し / menu: 保存して戻る"]
    with ui.QuestionScreen(header, summary=[scenario["title"], scenario["brief"]]) as screen:
        persist(scenario, terminal, assisted)
        while True:
            screen.refresh()
            try:
                raw = input("\n 復習 " + terminal.prompt_text())
            except (EOFError, KeyboardInterrupt):
                persist(scenario, terminal, assisted)
                return
            line = raw.strip()
            if line in ("menu", "quit"):
                persist(scenario, terminal, assisted)
                return
            if line == "mission":
                print(scenario["brief"])
                continue
            if line == "reset":
                terminal = prepare(scenario, root)
                hint_level = 0
                assisted = False
                persist(scenario, terminal, assisted)
                print("この課題の作業場所を初期状態に戻しました。")
                continue
            if line == "hint":
                hints = advice_hints(scenario)
                if hint_level >= len(hints):
                    print("助言はここまでです。手順を見るには answer（閲覧すると復習対象になります）。")
                    continue
                assisted = True
                print(hints[hint_level])
                hint_level += 1
                persist(scenario, terminal, assisted)
                continue
            if line == "answer":
                assisted = True
                persist(scenario, terminal, assisted, answer_viewed=True)
                print("\n".join(scenario["solution"]))
                print("復習対象に記録しました。reset してヒント・手本なしで達成すると解除されます。")
                continue
            if line == "check":
                good, message = check(scenario, terminal)
                print(message)
                if good:
                    record_result(scenario, assisted)
                    print(ui.status_line("ok", "総合復習クリア", "手本ありで達成。reset で自力の復習もできます。" if assisted else "ヒントなしで達成できました。"))
                    print(scenario["explanation"])
                    print("本物の bash で試す次の問題: " + " / ".join(scenario["practice"]))
                continue
            result = terminal.execute(raw.rstrip("\r") if terminal.progress.get("editor") else line)
            if result.output:
                print(result.output)
            persist(scenario, terminal, assisted)


# ---------------------------------------------------------------- 自由自在マップ
def _lesson_ids(mode, first=None, last=None, unit=None):
    ids = []
    for step in guided.lessons(mode):
        number = int(step["id"].rsplit("-", 1)[1])
        if unit is not None and step.get("unit") != unit:
            continue
        if first is not None and not first <= number <= last:
            continue
        ids.append(step["id"])
    return ids


def _practice(*prefixes):
    from engine.main import all_missions
    return [m.id for m in all_missions() if m.id.startswith(prefixes)]


def _pack(name):
    from curriculum.festival import packs
    return [s["id"] for pack, _, items in packs() if pack == name for s in items]


def _expert(*units):
    return [s["id"] for s in guided.lessons("expert")
            if s["id"].startswith(tuple(f"ex-{unit}-" for unit in units))]


def mastery_areas():
    """(分野名, レッスンID, 総合復習・課題まつりのID, 実践ミッションID) の一覧。"""
    from curriculum import advanced_lessons as adv
    return [
        ("ファイルとフォルダを自在に整理する",
         _lesson_ids("intro") + _lesson_ids("basic", 1, 19) + _lesson_ids("advanced", unit=adv._WILD) + _expert("archive_find"),
         ["ready-01", "ready-04"] + _pack("files"), _practice("1-")),
        ("ログやデータを検索・集計する",
         _lesson_ids("basic", 25, 32) + _lesson_ids("advanced", unit=adv._PIPE) + _lesson_ids("advanced", unit=adv._GREP) + _expert("textproc"),
         ["ready-02", "ready-07"] + _pack("logs"), _practice("2-", "EX-3", "EX-5")),
        ("vim で設定ファイルを書き換える",
         _lesson_ids("basic", 49, 66) + _lesson_ids("advanced", unit=adv._VIM),
         ["ready-03"] + _pack("config"), _practice("6-6", "3-1", "3-2")),
        ("プロセス・容量・環境・ソフトを管理する",
         _lesson_ids("basic", 20, 24) + _lesson_ids("advanced", unit=adv._ENV) + _lesson_ids("advanced", unit=adv._PROC)
         + _lesson_ids("advanced", unit=adv._DISK) + _expert("sample_unit"),
         ["ready-05", "ready-08"] + _pack("system") + _pack("sample_ops"), _practice("3-3", "3-4", "3-5", "3-6", "3-7", "3-8")),
        ("リモート作業と障害対応",
         _lesson_ids("basic", 33, 48) + _expert("network"), ["ready-06"] + _pack("incident"), _practice("4-")),
        ("自動化・サービス・コンテナ（実践）",
         _expert("services", "scripting"), [], _practice("5-", "6-1", "6-2", "6-3", "6-4", "6-5", "6-7", "6-8", "7-", "EX-1", "EX-2", "EX-4")),
        ("ユーザー・グループ・アクセス権を管理する", _expert("users"), [], []),
        ("Git で変更を記録・復旧する", _expert("git"), [], []),
        ("目的から手順を組み立てる総合演習", [],
         _pack("drills") + _pack("scenarios") + _pack("operations") + _pack("network_ops") + _pack("scripting") + _pack("backup_ops") + _pack("desktop_hw"), []),
        ("Web の認証・認可・設定を検証する", [], [], _practice("8-")),
        ("Linux の安全性を監査・修正する", [], [], _practice("9-")),
        ("証拠を保全して調査・報告する", [], [], _practice("10-")),
        ("ストレージ・起動・復旧を診断する", [], [], _practice("11-")),
        ("性能・更新・高度な権限を調べる", [], [], _practice("12-")),
        ("通信・TLS・データと構成を管理する", [], [], _practice("13-")),
        ("ブート・カーネル・ハードウェアを実践する", [], [], _practice("14-")),
        ("ストレージ構築・LVM・RAIDを実践する", [], [], _practice("15-")),
        ("SELinux・ACL・属性・資源制限を実践する", [], [], _practice("16-")),
        ("ネットワーク管理・共有・パッケージ・バイナリ調査を実践する", [], [], _practice("17-")),
        ("プロセス管理・暗号・コンテナ基盤・構成管理を実践する", [], [], _practice("18-")),
        ("補完・性能計測・ログ・暗号基盤の総点検を実践する", [], [], _practice("19-")),
        ("暗号化・VPN・SSHトンネルを実践する", [], [], _practice("20-")),
        ("DNS・DHCP・メール・LDAP・負荷分散を実践する", [], [], _practice("21-")),
        ("仮想化・NAT・Kubernetes・IaC・監視を実践する", [], [], _practice("22-")),
        ("バックアップ・DB・ストレージ応用・ログ運用を実践する", [], [], _practice("23-")),
        ("正規表現・シェル上級・パッケージ作成・カーネルビルドを実践する", [], [], _practice("24-")),
        ("ハッシュ・テキスト・シェル組み込みの総ざらいを実践する", [], [], _practice("25-")),
        ("ファイルシステム・ブロックデバイス工具の総ざらいを実践する", [], [], _practice("26-")),
        ("プロセス・資源・システム情報の総ざらいを実践する", [], [], _practice("27-")),
        ("ユーザー管理・systemd周辺・カーネルモジュール・設定ファイルの総ざらいを実践する", [], [], _practice("28-")),
        ("ネットワーク低レベル・パッケージ・マニュアル・SSH補助の総ざらいを実践する", [], [], _practice("29-")),
        ("Git実践（衝突・rebase・bisect・復旧・運用）を実践する", [], [], _practice("30-")),
        ("Vim・nano・Emacsを実践する", [], [], _practice("31-")),
        ("開発者ツールボックス（jq・curl・fzf・rg ほか）を実践する", [], [], _practice("32-")),
        ("言語環境・ビルド・デバッグ・品質ツールを実践する", [], [], _practice("33-")),
        ("SSH・tmux・リモート作業を実践する", [], [], _practice("34-")),
    ]


def mastery(d=None):
    """分野ごとの (名前, 達成数, 全体数) と全体の割合。"""
    d = d or save.load()
    lessons_done = set()
    for mode in guided.GUIDED_MODES:
        lessons_done |= set(d["learning"].get(mode, {}).get("completed", []))
    challenges_done = set(d["learning"].get("readiness", {}).get("completed", {}))
    cleared = set(d["cleared"])
    rows, done_all, total_all = [], 0, 0
    for name, lessons, challenges, missions in mastery_areas():
        done = len(set(lessons) & lessons_done) + len(set(challenges) & challenges_done) + len(set(missions) & cleared)
        total = len(lessons) + len(challenges) + len(missions)
        rows.append((name, done, total))
        done_all += done
        total_all += total
    return rows, (done_all / total_all if total_all else 0.0)


def mastery_lines(d=None):
    d = d or save.load()
    rows, ratio = mastery(d)
    lines = [f"Linux 自由自在度  {ui.progress_bar(ratio, 20)} {ratio * 100:.0f}%"]
    for name, done, total in rows:
        lines.append(f"  {ui.pad(ui.clip(name, 40), 40)} {ui.progress_bar(done / total if total else 0, 10)} {done}/{total}")
    records = d["learning"].get("readiness", {}).get("completed", {})
    challenge_ids = {s["id"] for s in scenarios()}
    independent = sum(records.get(key, {}).get("assisted") is False for key in challenge_ids)
    lines.append(f"  手本なしで解けた総合課題: {independent}/{len(challenge_ids)}（hint / answer を使った課題は復習できます）")
    if ratio >= 1 and independent == len(challenge_ids):
        lines.append(ui.c("すべて制覇！ Linux 自由自在マスターです。", "bold", "bmagenta"))
    else:
        lines.append("全分野の学習と、手本なしの総合課題に取り組み、実践モードで本物の bash でも確かめましょう。")
    return lines


# ---------------------------------------------------------------- 課題まつりのメニュー
def _groups():
    from curriculum.festival import packs
    from curriculum.readiness import SCENARIOS
    return [("基本の総合復習", SCENARIOS)] + [(title, items) for _, title, items in packs()]


def _status(completed, scenario_id, review=False):
    if review:
        return ui.c("要復習", "yellow")
    result = completed.get(scenario_id)
    return ui.c("未達成", "dim") if result is None else ui.c("△手本あり", "yellow") if result["assisted"] else ui.c("◎自力達成", "bold")


def review_scenarios(d=None):
    """未達成の課題を含め、手本を見た課題を通常の教材順に並べる。"""
    d = save.load() if d is None else d
    review = d.get("review", {})
    return [s for s in scenarios() if f"festival:{s['id']}" in review]


def _choose_in_group(title, items, *, review_only=False):
    while True:
        ui.clear()
        d = save.load()
        if review_only:
            items = review_scenarios(d)
            if not items:
                ui.flash("復習対象はありません。")
                return
        completed = d["learning"].get("readiness", {}).get("completed", {})
        review_ids = set(save.review_ids(d, "festival"))
        print(ui.header(["課題まつり", title], ""))
        print("\n  " + ui.c("* 基本 / ** 組み合わせ / *** 総合", "dim") + "\n")
        tw = max(20, ui.term_width() - 2 - 24)
        for index, scenario in enumerate(items, 1):
            stars = "*" * scenario.get("level", 1)
            print(f"  {ui.pad(ui.c(f'[{index}]', 'bold', 'accent'), 4)} {ui.pad(ui.c(stars, 'dim'), 4)} "
                  f"{ui.pad(ui.clip(scenario['title'], tw), tw)} {_status(completed, scenario['id'], scenario['id'] in review_ids)}")
        print()
        print(ui.footer(("番号", "挑戦"), ("Enter", "次の未達成"), ("b", "戻る")))
        print(ui.take_flash(), end="")
        try:
            choice = input(ui.c("\n  > ", "bold", "accent")).strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        if choice in ("b", "q", "menu"):
            return
        if choice == "":
            target = next((s for s in items if s["id"] not in completed), None)
            if target is None:
                print("  このパックはすべて達成済みです。番号を選んで復習できます。")
                continue
            play(target)
        elif choice.isdigit() and 1 <= int(choice) <= len(items):
            play(items[int(choice) - 1])
        else:
            ui.invalid_choice(choice, f"1〜{len(items)} の番号、Enter、b")


def run():
    while True:
        ui.clear()
        d = save.load()
        progress = d["learning"].get("readiness", {})
        completed = progress.get("completed", {})
        groups = _groups()
        review_items = review_scenarios(d)
        total = sum(len(items) for _, items in groups)
        solo = sum(1 for _, items in groups for s in items if completed.get(s["id"], {"assisted": True})["assisted"] is False)
        print(ui.header(["課題まつり"], f"{ui.progress_bar(solo / total if total else 0, 8)} 自力 {solo}/{total}"))
        print("\n  " + ui.c("目的だけを読み、自分で手順を組み立てる力試しです。正解の手順は 1 つではありません。", "bold"))
        print(ui.c(f"  全 {total} 課題。hint や answer を使った達成は △ で記録します。", "dim"))
        print()
        lines = mastery_lines(d)
        print("  " + lines[0])
        print(ui.c("  " + ui.clip(lines[-2].strip().split("（")[0], ui.term_width() - 6), "dim"))
        print()
        tw = max(16, ui.term_width() - 2 - 36)
        for index, (title, items) in enumerate(groups, 1):
            done = sum(1 for s in items if s["id"] in completed)
            mine = sum(1 for s in items if s["id"] in completed and not completed[s["id"]]["assisted"])
            print(f"  {ui.pad(ui.c(f'[{index}]', 'bold', 'accent'), 4)} {ui.pad(ui.clip(title, tw), tw)} "
                  f"{ui.progress_bar(done / len(items), 8)} {ui.pad(f'{done}/{len(items)}', 6)}" + ui.c(f"自力 {mine}", "dim"))
        print(f"  [r] 復習対象  {len(review_items)} 課題")
        print()
        print(ui.footer(("番号", "開く"), ("r", "復習対象"), ("Enter", "前回の課題"), ("b", "戻る")))
        print(ui.take_flash(), end="")
        try:
            choice = input(ui.c("\n  > ", "bold", "accent")).strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        if choice in ("b", "q", "menu"):
            return
        if choice == "r":
            if review_items:
                _choose_in_group("復習対象（reset して自力で再挑戦）", review_items, review_only=True)
            else:
                ui.flash("復習対象はありません。")
        elif choice == "":
            active = progress.get("active")
            target = next((s for s in scenarios() if s["id"] == active), scenarios()[0])
            play(target)
        elif choice.isdigit() and 1 <= int(choice) <= len(groups):
            _choose_in_group(*groups[int(choice) - 1])
        else:
            ui.invalid_choice(choice, f"1〜{len(groups)} の番号、r、Enter、b")
