# Copyright (c) 2026 leo0607y
"""初心者向けの段階学習と模擬ターミナル。ホストのシェル・sudo・apt は実行しない。"""
from dataclasses import dataclass
from copy import deepcopy
from contextlib import contextmanager
import fnmatch
import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import stat

from engine import commands, runner, save, textcmd, ui, vim_sim
from engine.guidance import advice_only, staged_hints

MODE_NAMES = {"intro": "はじめてモード", "basic": "基礎練習モード", "advanced": "応用練習モード",
              "expert": "達人モード", "practice": "実践モード"}
GUIDED_MODES = ("intro", "basic", "advanced", "expert")
INTRO_SHOWN_ANSWERS = 5  # はじめてモードは、最初の5課題だけ入力するコマンドを表示する
PACKAGES = {
    "tree": ("フォルダの構造を枝分かれの図で表示するコマンド", "2.1.1-training"),
    "curl": ("URL からデータを取得するコマンド", "8.5.0-training"),
    "jq": ("JSON 形式のデータを読みやすく整理するコマンド", "1.7-training"),
    "vim": ("高機能なテキストエディタ。サーバーで設定ファイルを書き換えるときによく使う", "9.1-training"),
}
# 最初から入っている扱いのコマンド（which で場所を表示できる）
BUILTIN_COMMANDS = ("echo", "pwd", "ls", "cat", "cd", "mkdir", "touch", "cp", "mv", "rm", "chmod",
                    "grep", "wc", "head", "tail", "find", "history", "hostname", "whoami", "sudo",
                    "apt", "apt-get", "ssh", "scp", "man", "false", "sort", "uniq", "cut", "env", "printenv",
                    "export", "unset", "ps", "kill", "pgrep", "df", "du", "free", "diff")
DEFAULT_ENV = {"HOME": "/home/learner", "USER": "learner", "SHELL": "/bin/bash",
               "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "ja_JP.UTF-8"}
# 模擬のプロセス一覧。実際の PC のプロセスは読まず、止めもしない。
DEFAULT_PROCESSES = [
    {"pid": 1, "user": "root", "cmd": "/sbin/init", "cpu": 0.0, "mem": 0.3},
    {"pid": 512, "user": "root", "cmd": "/usr/sbin/sshd -D", "cpu": 0.0, "mem": 0.2},
    {"pid": 845, "user": "root", "cmd": "/usr/sbin/cron -f", "cpu": 0.0, "mem": 0.1},
    {"pid": 2001, "user": "learner", "cmd": "-bash", "cpu": 0.0, "mem": 0.1},
]
SHELL_PID = 2001
SIGNALS = {"-9": "KILL", "-KILL": "KILL", "-SIGKILL": "KILL", "-15": "TERM", "-TERM": "TERM", "-SIGTERM": "TERM"}
VAR_RE = re.compile(r"\$(\{[A-Za-z_][A-Za-z0-9_]*\}|[A-Za-z_][A-Za-z0-9_]*)")
ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
GLOB_CHARS = set("*?[")
# パイプの後ろで、前のコマンドの出力を入力として読むコマンド
READS_STDIN = ("cat", "grep", "sort", "uniq", "cut", "wc", "head", "tail")


@dataclass
class Result:
    output: str = ""
    code: int = 0


class TrainingError(Exception):
    pass


class Terminal:
    """限定した書式を解釈する練習環境。外部コマンドの実行や実環境の参照はしない。"""
    # Windows はファイル権限の仕組みが Linux と違うため、権限は進捗データ上で模擬する。
    VIRTUAL_MODES = os.name == "nt"

    def __init__(self, root, progress):
        if Path(root).is_symlink():
            raise TrainingError("練習フォルダにシンボリックリンクは使えません。")
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.progress = progress
        self.progress.setdefault("cwd", ".")
        self.progress.setdefault("packages", [])
        self.progress.setdefault("apt_updated", False)
        self.progress.setdefault("remote", False)
        self.progress.setdefault("remote_cwd", ".")
        self.progress.setdefault("ssh_known", False)
        self.progress.setdefault("ssh_pending", False)
        self.progress.setdefault("history", [])
        self.progress.setdefault("last_status", 0)
        self.progress.setdefault("command_events", [])
        self.progress.setdefault("editor", None)
        self.progress.setdefault("env", dict(DEFAULT_ENV))
        self.progress.setdefault("shell_vars", {})
        self.progress.setdefault("processes", [dict(p) for p in DEFAULT_PROCESSES])
        original_remote = self.progress["remote"]
        self.progress["remote"] = False
        original_cwd = self.progress["cwd"]
        self.progress["cwd"] = "."
        for name, content in {"welcome.txt": "LinuxDOJOへようこそ！\n", ".memo": "見つけました！\n"}.items():
            path = self.path(name)
            if not path.exists():
                path.write_text(content, encoding="utf-8")
                self.set_mode(path, 0o644)
        self.progress["cwd"] = original_cwd
        remote_root = self.root / ".remote"
        if remote_root.is_symlink():
            raise TrainingError("模擬サーバーの保存先にシンボリックリンクは使えません。")
        if remote_root.exists() and not remote_root.is_dir():
            remote_root.unlink()
        remote_root.mkdir(exist_ok=True)
        self.progress["remote"] = True
        for name, content in {"server-note.txt": "これは練習用サーバーのファイルです。\n", "download.txt": "server download\n"}.items():
            target = self.path("/home/learner/" + name)
            if not target.exists():
                self.restore_file("/home/learner/" + name, content)
        self.progress["remote"] = original_remote
        try:
            if not self.path(".").is_dir():
                self.set_cwd(".")
        except TrainingError:
            self.set_cwd(".")

    @property
    def cwd(self):
        return self.progress["remote_cwd" if self.progress["remote"] else "cwd"]

    @property
    def active_root(self):
        return self.root / ".remote" if self.progress["remote"] else self.root

    @property
    def hostname(self):
        return "training-server" if self.progress["remote"] else "dojo-local"

    def set_cwd(self, value):
        self.progress["remote_cwd" if self.progress["remote"] else "cwd"] = value

    @property
    def display_cwd(self):
        return "/home/learner" + ("/" + self.cwd if self.cwd != "." else "")

    def path(self, value):
        if value == "~" or value.startswith("~/"):
            value = "/home/learner" + value[1:]
        if value.startswith("/"):
            if value == "/home/learner":
                value = "."
            elif value.startswith("/home/learner/"):
                value = value[len("/home/learner/"):]
            else:
                raise TrainingError("この練習では /home/learner の中だけを使います。pwd で現在地を確認しましょう。")
            path = self.active_root / value
        else:
            path = self.active_root / self.cwd / value
        # 自動生成した教材ファイル以外のリンクをたどって、実環境を操作しない。
        if any(p.is_symlink() for p in [path, *path.parents] if p != self.root.parent):
            raise TrainingError("この模擬ターミナルではシンボリックリンクを扱いません。")
        resolved = path.resolve()
        if resolved != self.active_root and self.active_root not in resolved.parents:
            raise TrainingError("練習フォルダの外には移動できません。cd /home/learner で練習の開始位置へ戻れます。")
        if not self.progress["remote"] and (resolved == self.root / ".remote" or self.root / ".remote" in resolved.parents):
            raise TrainingError("模擬サーバーのファイルは ssh で接続するか scp で転送して扱いましょう。")
        return resolved

    def _mode_key(self, path):
        return path.relative_to(self.root).as_posix()

    def mode_of(self, path):
        """ファイルの権限 (例: 0o644) を返す。存在しなければ FileNotFoundError。"""
        if not self.VIRTUAL_MODES:
            return stat.S_IMODE(path.stat().st_mode)
        path.stat()
        default = 0o755 if path.is_dir() else 0o644
        return self.progress.setdefault("modes", {}).get(self._mode_key(path), default)

    def set_mode(self, path, mode):
        if not self.VIRTUAL_MODES:
            path.chmod(mode)
            return
        path.stat()
        modes = self.progress.setdefault("modes", {})
        if mode == (0o755 if path.is_dir() else 0o644):
            modes.pop(self._mode_key(path), None)  # 既定の権限は保存しない
        else:
            modes[self._mode_key(path)] = mode

    def created(self, path, existed, mode=0o666):
        """新規作成時だけ、模擬シェルの umask を初期権限へ適用する。"""
        if not existed:
            self.forget_mode(path)
            mask = self.progress.get("users", {}).get("umask", 0o022)
            self.set_mode(path, mode & ~mask)

    def _write_output(self, target, text, append):
        path = self.path(target)
        existed = path.exists()
        with path.open("a" if append else "w", encoding="utf-8") as stream:
            stream.write(text)
        self.created(path, existed)

    def forget_mode(self, path):
        """削除・移動したファイル（フォルダなら中身も）の模擬権限を消す。"""
        if not self.VIRTUAL_MODES:
            return {}
        modes = self.progress.setdefault("modes", {})
        key = self._mode_key(path)
        removed = {}
        for name in list(modes):
            if name == key or name.startswith(key + "/"):
                removed[name[len(key):]] = modes.pop(name)
        return removed

    def move_mode(self, source, dest):
        if not self.VIRTUAL_MODES:
            return
        self.forget_mode(dest)
        modes = self.progress.setdefault("modes", {})
        for suffix, mode in self.forget_mode(source).items():
            modes[self._mode_key(dest) + suffix] = mode

    def ensure_directory(self, path):
        """教材のディレクトリと同名の練習ファイルがあっても復元する。"""
        current = self.active_root
        for part in path.relative_to(self.active_root).parts:
            current = self.path("/home/learner/" + (current / part).relative_to(self.active_root).as_posix())
            if current.exists() and not current.is_dir():
                current.unlink()
            existed = current.exists()
            current.mkdir(exist_ok=True)
            if not existed:
                # 教材の初期配置は学習者やホストの umask に依存させない。
                self.set_mode(current, 0o755)

    def restore_file(self, name, content):
        target = self.path(name)
        self.ensure_directory(target.parent)
        if target.is_dir():
            shutil.rmtree(target)
        self.forget_mode(target)
        target.write_text(content, encoding="utf-8")
        self.set_mode(target, 0o644)

    def complete(self, line):
        """Tab 補完の候補。(置き換えを始める位置, 候補の一覧) を返す。状態は変えない。

        最初の語は使えるコマンド名、2語目以降は「いまいる場所」のファイルとフォルダ。
        引用符や記号を含む入力、オプション（-で始まる語）、エディター操作中は補完しない。
        """
        if self.progress.get("editor") or any(ch in line for ch in "'\"\\$<>"):
            return len(line), []
        if any(ch in line for ch in "|;&\n"):
            tail = re.split(r"&&|\|\||[;|\n]", line)[-1]
            if "&" in tail:
                return len(line), []
            offset = len(line) - len(tail) + len(tail) - len(tail.lstrip())
            start, candidates = self.complete(tail.lstrip())
            return offset + start, candidates
        if line.startswith("sudo "):
            start, candidates = self.complete(line[5:])
            return start + 5, candidates
        start = line.rfind(" ") + 1
        word = line[start:]
        if not line[:start].strip():
            packages = self.progress.get("packages", [])
            names = set(BUILTIN_COMMANDS) | set(packages) | {n for n in commands.names() if commands.available(n, packages)}
            return start, sorted(n for n in names if n.startswith(word))
        if word.startswith("-"):
            return start, []
        slash = word.rfind("/")
        folder_part, base = (word[:slash + 1], word[slash + 1:]) if slash >= 0 else ("", word)
        try:
            entries = sorted(self.path(folder_part or ".").iterdir(), key=lambda p: p.name)
        except (TrainingError, OSError):
            return start, []
        found = []
        for entry in entries:
            name = entry.name
            if name == ".remote" or not name.startswith(base) or (name.startswith(".") and not base.startswith(".")):
                continue
            found.append(folder_part + name + ("/" if entry.is_dir() else ""))
        return start, found

    def prompt_text(self):
        editor = self.progress.get("editor")
        if editor:
            mode = "-- INSERT --" if editor["mode"] == "insert" else "NORMAL"
            return f"vim {editor['name']} [{mode}] > "
        return f"練習 learner@{self.hostname} {self.display_cwd} $ "

    def open_editor(self, name, lines=None, **state):
        path = self.path(name)
        if path.is_dir():
            raise TrainingError("フォルダは vim で開けません。ファイル名を指定しましょう。")
        exists = path.exists()
        if lines is None:
            lines = path.read_text(encoding="utf-8").splitlines() if exists else []
        editor = vim_sim.new_state(name, path.relative_to(self.active_root).as_posix(),
                                   self.progress["remote"], lines, exists)
        editor.update(state)
        self.progress["editor"] = editor
        return editor

    def _editor_input(self, line):
        editor = self.progress["editor"]
        message, code, action = vim_sim.handle(editor, line)
        if action in ("write", "write_quit"):
            try:
                path = self._side_path("/home/learner/" + editor["key"], editor["remote"])
                if not path.parent.is_dir():
                    raise FileNotFoundError()
                existed = path.exists()
                path.write_text("".join(x + "\n" for x in editor["lines"]), encoding="utf-8")
                self.created(path, existed)
            except (TrainingError, OSError):
                return Result(vim_sim.render(editor, f'E212: Can\'t open file for writing（"{editor["name"]}" を保存できません。保存先のフォルダを確認しましょう）'), 1)
            editor.update(modified=False, new_file=False)
            message = f'"{editor["name"]}" {len(editor["lines"])}L written（保存しました）'
        if action in ("quit", "write_quit"):
            self.progress["editor"] = None
            return Result((message + "\n" if message else "") + "vim を終了して、ターミナルに戻りました。", code)
        return Result(vim_sim.render(editor, message), code)

    def _vim(self, cmd, rest):
        if "vim" not in self.progress["packages"]:
            return Result(f"Command '{cmd}' not found, but can be installed with:\n"
                          "sudo apt install vim\n"
                          "（訓練用の表示です。この練習では vim がまだ入っていません）", 127)
        if rest == ["--version"]:
            return Result("VIM - Vi IMproved 9.1（訓練用シミュレーター）")
        if len(rest) != 1 or rest[0].startswith("-"):
            raise TrainingError("この練習では vim ファイル名 の形で開きます。例: vim memo.txt")
        editor = self.open_editor(rest[0])
        note = "新しいファイルです。" if editor["new_file"] else "ファイルを開きました。"
        return Result(vim_sim.render(editor, note + "今はノーマルモードです。文字を書くには i を入力します。"))

    def execute(self, line):
        self.last_execution = []
        if self.progress.get("editor"):
            return self._editor_input(line)
        try:
            parts = split_commands(line)
        except TrainingError as error:
            return Result(str(error), 2)
        result, output = Result(), []
        for connector, command in parts:
            if connector == "&&" and result.code != 0 or connector == "||" and result.code == 0:
                continue
            host = self.hostname
            context = {key: self.progress[key] for key in ("cwd", "remote_cwd", "remote", "last_status")}
            result = self._execute_line(command)
            self.last_execution.append((command, result, context))
            if result.output:
                output.append(result.output)
            self.progress["command_events"].append({"line": command.strip(), "code": result.code, "host": host,
                                                    "context": context, "output_digest": output_digest(result.output),
                                                    "output_counts": count_output(result.output),
                                                    "listing": getattr(result, "listing", None)})
            self.progress["last_status"] = result.code
        if line.strip():
            self.progress["history"].append(line.strip())
        return Result("\n".join(output), result.code)

    # ---- シェルの展開（変数・ワイルドカード）
    def variable(self, name):
        if name in self.progress["shell_vars"]:
            return self.progress["shell_vars"][name]
        return self.progress["env"].get(name, "")

    def expand_variables(self, line):
        """$NAME / ${NAME} を値に置き換える。'...' の中は本物と同じく置き換えない。"""
        output, quote, index = [], None, 0
        while index < len(line):
            char = line[index]
            if char == "\\" and quote != "'" and index + 1 < len(line):
                output.append(line[index:index + 2])
                index += 2
                continue
            if char in "'\"" and quote in (None, char):
                quote = None if quote == char else char
            elif char == "$" and quote != "'":
                match = VAR_RE.match(line, index)
                if match:
                    value = self.variable(match.group(1).strip("{}"))
                    if quote == '"':
                        output.append(value.replace("\\", "\\\\").replace('"', '\\"'))
                    elif value:
                        output.append(shlex.quote(value))
                    index = match.end()
                    continue
            output.append(char)
            index += 1
        return "".join(output)

    def expand_globs(self, args):
        """* ? [ ] を、練習フォルダの中で一致する名前に広げる。一致がなければそのまま。"""
        if not args or args[0] in ("find", "export", "unset"):
            return args
        output = [args[0]]
        for arg in args[1:]:
            pattern_arg = getattr(arg, "glob_pattern", arg)
            if arg.startswith("-") or not GLOB_CHARS & set(pattern_arg) or not getattr(arg, "has_glob", True):
                output.append(arg)
                continue
            head, _, pattern = pattern_arg.rpartition("/")
            if GLOB_CHARS & set(head):
                output.append(arg)
                continue
            if arg.startswith("/") and not head:
                head = "/"
            base = self.path(head or ".")
            names = []
            if base.is_dir():
                for item in sorted(base.iterdir()):
                    if item.is_symlink() or (not self.progress["remote"] and item == self.root / ".remote"):
                        continue
                    if item.name.startswith(".") and not pattern.startswith("."):
                        continue
                    if fnmatch.fnmatchcase(item.name, pattern):
                        names.append((head.rstrip("/") + "/" if head else "") + item.name)
            output.extend(names or [arg])
        return output

    def _read_input(self, cmd, files, stdin):
        if files:
            return "".join(self.path(x).read_text(encoding="utf-8") for x in files)
        if stdin is not None:
            return stdin + "\n" if stdin else ""
        raise TrainingError(f"{cmd} の後ろにファイル名を書くか、| で前のコマンドの結果を渡します。")

    def _pipeline(self, stages):
        if any(not stage for stage in stages):
            raise TrainingError("| の前と後ろにコマンドを書きます。例: cat access.log | grep 404")
        output, result = None, Result()
        for index, stage in enumerate(stages):
            args, input_file, redirect = [], None, None
            position = 0
            while position < len(stage):
                token = stage[position]
                if shell_operator(token, ("<", ">", ">>")):
                    if position + 1 >= len(stage) or shell_operator(stage[position + 1]):
                        raise TrainingError("リダイレクトの後ろにファイル名を1つ指定します。")
                    name = stage[position + 1]
                    if token == "<":
                        if input_file is not None:
                            raise TrainingError("入力元は1つ指定しましょう。")
                        input_file = name
                    else:
                        if redirect is not None:
                            raise TrainingError("保存先は1つ指定しましょう。")
                        redirect = (token, name)
                    position += 2
                else:
                    args.append(token)
                    position += 1
            if not args:
                raise TrainingError("実行するコマンドを書きましょう。")
            if redirect and index != len(stages) - 1:
                raise TrainingError("> や >> での保存は、パイプの一番最後に書きます。")
            if input_file is not None:
                text = self.path(input_file).read_text(encoding="utf-8")
                output = text[:-1] if text.endswith("\n") else text
            previous_listing = getattr(result, "listing", None) if index and input_file is None else None
            previous_output = output
            result = self._execute(self.expand_globs(args), stdin=output)
            if previous_listing and result.code == 0 and previous_output is not None:
                rows = previous_listing.get("rows", {})
                shown = result.output.splitlines()
                if shown and all(row in rows.values() for row in shown):
                    kept = {name: row for name, row in rows.items() if row in shown}
                    # Ambiguous duplicate labels must retain their full multiplicity.
                    if sorted(kept.values()) == sorted(shown):
                        result.listing = {**previous_listing, "rows": kept,
                                          "entries": {name: previous_listing["entries"][name] for name in kept}}
                elif not shown and not previous_output:
                    result.listing = previous_listing
            output = result.output
            if redirect:
                self._write_output(redirect[1], output + ("\n" if output else ""), redirect[0] == ">>")
                result = Result(code=result.code)
        return result

    def _execute_line(self, line):
        try:
            if "\u3000" in line:
                return Result("全角スペースが入っています。コマンドと対象の間は、半角スペースで区切りましょう。", 1)
            line = self.expand_variables(line)
            segments = split_pipes(line)
            args = shell_words(line)
            if not args:
                return Result("コマンドを入力して Enter を押してください。", 1)
            if args[0] in ("$", "#") or args[0].endswith("$"):
                return Result("$ は入力待ちの印です。$ を除いたコマンドだけ入力しましょう。", 1)
            if any(shell_operator(a, ("||", "&&", ";", "&", "2>", "<<")) for a in args):
                return Result("この模擬端末では &・2>・<< の書式は扱いません。逐次実行には ;、条件付き実行には && や || が使えます。", 1)
            if self.progress["ssh_pending"]:
                if args == ["no"]:
                    self.progress["ssh_pending"] = False
                    return Result("Host key verification failed. 接続を中止しました。管理者から別経路で指紋を確認しましょう。", 255)
                if args == ["yes"]:
                    self.progress.update(ssh_pending=False, ssh_known=True, remote=True, remote_cwd=".")
                    return Result("接続先の指紋を確認済みとして模擬接続しました。learner@training-server（実通信なし）")
                return Result("接続確認中です。指紋を別経路で確認できたら yes、不明なら no を入力します。", 1)
            return self._pipeline([shell_words(segment) for segment in segments])
        except (TrainingError, OSError, ValueError) as error:
            if isinstance(error, textcmd.UsageError):
                message = str(error)
            elif isinstance(error, FileNotFoundError):
                message = "ファイルまたはフォルダが見つかりません。ls で名前を確認しましょう。"
            elif isinstance(error, FileExistsError):
                message = "同じ名前がすでにあります。ls で確認しましょう。"
            elif isinstance(error, IsADirectoryError):
                message = "これはフォルダです。cat はファイルの内容を読むコマンドです。"
            elif isinstance(error, OSError):
                message = "その操作はできません。名前と、ファイルかフォルダかを ls で確認しましょう。"
            else:
                message = str(error)
            return Result(message, 1)

    def _execute(self, args, admin=False, stdin=None):
        cmd, rest = args[0], args[1:]
        if ASSIGN_RE.match(cmd) and not rest:
            name, _, value = cmd.partition("=")
            if name in self.progress["env"]:
                self.progress["env"][name] = value
            else:
                self.progress["shell_vars"][name] = value
            return Result()
        handled = self._text_command(cmd, rest, stdin)
        if handled is not None:
            return handled
        handled = self._system_command(cmd, rest, admin)
        if handled is not None:
            return handled
        if cmd == "false" and not rest:
            return Result(code=1)
        if cmd == "hostname" and not rest:
            return Result(self.hostname)
        if cmd == "history" and not rest:
            return Result("\n".join(f"{i}  {value}" for i, value in enumerate(self.progress["history"] + ["history"], 1)))
        if (cmd == "ls" and rest == ["--help"]) or (cmd == "man" and rest == ["ls"]):
            return Result("LS（訓練用の要約）\n使い方: ls [オプション] [場所]\n-a 隠しファイルも表示\n-l 権限やサイズを詳しく表示\n本物の man は q で閉じます。この模擬画面は自動で入力待ちに戻ります。")
        if cmd == "find" and len(rest) == 3 and rest[1] == "-name":
            base = self.path(rest[0])
            if not base.is_dir():
                raise TrainingError("find の検索開始場所はフォルダを指定しましょう。")
            found = []
            def visit(folder, depth=0):
                if depth > 12:
                    return
                for item in sorted(folder.iterdir()):
                    if item.is_symlink() or (not self.progress["remote"] and item == self.root / ".remote"):
                        continue
                    if fnmatch.fnmatch(item.name, rest[2]):
                        prefix = "./" if rest[0] == "." else rest[0].rstrip("/") + "/"
                        found.append(prefix + item.relative_to(base).as_posix())
                    if item.is_dir():
                        visit(item, depth + 1)
            visit(base)
            return Result("\n".join(found))
        if cmd in ("vim", "vi"):
            return self._vim(cmd, rest)
        if cmd in PACKAGES and rest == ["--version"]:
            if cmd not in self.progress["packages"]:
                return Result(f"Command '{cmd}' not found, but can be installed with:\nsudo apt install {cmd}", 127)
            return Result(f"{cmd} {PACKAGES[cmd][1]}（訓練用シミュレーター）")
        if cmd == "diff" and len(rest) == 2:
            old, new = (self.path(x).read_text(encoding="utf-8").splitlines() for x in rest)
            return Result(*textcmd.diff(rest[0], old, rest[1], new))
        if cmd == "which" and rest:
            found = []
            for name in rest:
                if name in BUILTIN_COMMANDS or commands.available(name, self.progress["packages"]) or name in self.progress["packages"] or (name == "vi" and "vim" in self.progress["packages"]):
                    found.append(f"/usr/bin/{name}")
            return Result("\n".join(found), 0 if len(found) == len(rest) else 1)
        if cmd == "ssh":
            return self._ssh(rest)
        if cmd == "scp":
            return self._scp(rest)
        if cmd == "exit" and not rest:
            if self.progress["remote"]:
                self.progress["remote"] = False
                return Result("Connection to training-server closed. dojo-local に戻りました（模擬）。")
            return Result("ここは手元の模擬端末です。menu で学習メニューへ戻れます。")
        if cmd == "sudo":
            if not rest:
                raise TrainingError("sudo の後ろに実行するコマンドをスペースで続けます。例: sudo whoami")
            if rest[0] not in ("whoami", "apt", "kill") and not commands.sudo_allowed(rest[0]):
                raise TrainingError("練習用 sudo は一部のコマンドにだけ使えます。実際の管理者権限は使いません。")
            return self._execute(rest, admin=True, stdin=stdin)
        if cmd == "echo":
            if rest == ["$?"]:
                return Result(str(self.progress["last_status"]))
            redirect = next((i for i, a in enumerate(rest) if shell_operator(a, (">", ">>"))), None)
            if redirect is not None:
                if len(rest) != redirect + 2:
                    raise TrainingError("保存先を1つ指定します。例: echo hello > note.txt")
                self._write_output(rest[-1], " ".join(rest[:redirect]) + "\n", rest[redirect] == ">>")
                return Result()
            return Result(" ".join(rest))
        if cmd == "pwd" and (not rest or rest in (["-P"], ["-L"], ["--physical"], ["--logical"])):
            return Result(self.display_cwd)
        if cmd == "whoami" and not rest:
            return Result("root" if admin else "learner")
        if cmd == "cd" and len(rest) <= 1:
            dest = self.path(rest[0] if rest else "/home/learner")
            if not dest.is_dir():
                raise TrainingError("移動先のフォルダがありません。ls で確認しましょう。")
            self.set_cwd(dest.relative_to(self.active_root).as_posix())
            return Result()
        if cmd == "ls":
            flags = [x for x in rest if x.startswith("-")]
            if any(not set(x[1:]) <= set("alh") or x == "-" for x in flags):
                raise TrainingError("この練習で使える ls のオプションは -a、-l、-h です。")
            options = "".join(flags)
            targets = [x for x in rest if not x.startswith("-")] or ["."]
            output = []
            for value in targets:
                p = self.path(value)
                if not p.exists():
                    raise FileNotFoundError()
                items = sorted(p.iterdir()) if p.is_dir() else [p]
                for item in items:
                    if item.is_symlink() or (not self.progress["remote"] and item == self.root / ".remote"):
                        continue
                    if item.name.startswith(".") and "a" not in options:
                        continue
                    label = item.name + ("/" if item.is_dir() else "")
                    if "l" in options:
                        kind = stat.S_IFDIR if item.is_dir() else stat.S_IFREG
                        label = f"{stat.filemode(kind | self.mode_of(item))} learner {item.stat().st_size:>4} {label}"
                    output.append(label)
            result = Result("\n".join(output))
            result.listing = listing_view(self, rest)
            return result
        if cmd == "mkdir" and rest:
            parents = "-p" in rest
            for value in rest:
                if value == "-p":
                    continue
                if value.startswith("-"):
                    raise TrainingError("mkdir のオプションは -p が使えます。")
                path = self.path(value)
                missing = []
                current = path
                while not current.exists() and current != self.active_root:
                    missing.append(current)
                    current = current.parent
                path.mkdir(parents=parents, exist_ok=parents)
                for directory in reversed(missing):
                    self.created(directory, False, 0o777)
            return Result()
        if cmd == "touch" and rest:
            for value in rest:
                path = self.path(value)
                existed = path.exists()
                path.touch()
                self.created(path, existed)
            return Result()
        if cmd in ("cp", "mv") and len(rest) >= 2:
            if any(x.startswith("-") for x in rest):
                raise TrainingError(f"この練習の {cmd} はオプションなしで、ファイルをコピー・移動します。")
            *sources, target = rest
            target_path = self.path(target)
            if len(sources) > 1 and not target_path.is_dir():
                raise TrainingError(f"複数のファイルを {cmd} するときは、最後に送り先のフォルダを書きます。")
            for value in sources:
                source = self.path(value)
                if source.is_dir():
                    raise TrainingError("この練習ではフォルダではなく、ファイルをコピー・移動します。")
                dest = target_path
                if dest.is_dir():
                    dest = self.path("/home/learner/" + (dest / source.name).relative_to(self.active_root).as_posix())
                if cmd == "cp":
                    existed = dest.exists()
                    shutil.copyfile(source, dest)
                    # 新規の宛先は元の権限から umask を除く。既存の宛先の権限は変えない。
                    self.created(dest, existed, self.mode_of(source))
                else:
                    os.replace(source, dest)
                    self.move_mode(source, dest)
            return Result()
        if cmd == "rm" and rest:
            if any(x.startswith("-") and x not in ("-f", "--force", "--") for x in rest):
                raise TrainingError("この練習の rm はファイルのみ削除します。フォルダの再帰削除は扱いません。")
            force = "-f" in rest or "--force" in rest
            for value in rest:
                if value in ("-f", "--force", "--"):
                    continue
                target = self.path(value)
                target.unlink(missing_ok=force)
                self.forget_mode(target)
            return Result()
        if cmd == "chmod" and len(rest) >= 2:
            spec, *names = rest
            for name in names:
                path = self.path(name)
                self.set_mode(path, chmod_mode(spec, self.mode_of(path)))
            return Result()
        if cmd == "tree" and len(rest) <= 1:
            if "tree" not in self.progress["packages"]:
                return Result("tree: コマンドがまだ入っていません。sudo apt install tree で追加できます（訓練用）。", 127)
            root = self.path(rest[0] if rest else ".")
            if not root.is_dir():
                raise TrainingError("tree はフォルダを指定してください。")
            lines = ["."]
            def visit(p, depth=0):
                if depth > 12:
                    return
                for child in sorted(p.iterdir()):
                    if child.is_symlink() or child.name.startswith("."):
                        continue
                    lines.append("  " * depth + "└── " + child.name)
                    if child.is_dir():
                        visit(child, depth + 1)
            visit(root)
            return Result("\n".join(lines))
        if cmd == "apt":
            return self._apt(rest, admin)
        plugin = commands.lookup(cmd)
        if plugin is not None:
            result = plugin(self, rest, stdin=stdin, admin=admin)
            if result is None and cmd in CLUSTER_SAFE:
                # -tln と -t -l -n のように、束ねても分けても同じ意味の書き方を相互に試す。
                for alternative in _flag_forms(rest):
                    result = plugin(self, alternative, stdin=stdin, admin=admin)
                    if result is not None:
                        break
            if result is not None:
                return result
        raise TrainingError(f"{cmd}: この模擬ターミナルでは未対応の入力です。スペルを確認し、hint で手がかりを見てみましょう。")

    def _text_command(self, cmd, rest, stdin):
        """パイプでも使うテキスト処理。対象外のコマンドなら None。"""
        if cmd not in READS_STDIN or (cmd == "cat" and not rest and stdin is None):
            return None
        if cmd == "cat":
            flags, _, files = textcmd.split_flags(rest, "n")
            text = self._read_input(cmd, files, stdin)
            lines = text.splitlines()
            if "n" in flags:
                return Result("\n".join(f"{i:>6}\t{x}" for i, x in enumerate(lines, 1)))
            return Result(text.rstrip("\n"))
        if cmd == "grep":
            flags, _, rest = textcmd.split_flags(rest, "ivcnEl")
            if not rest:
                raise TrainingError("grep の後ろに探す文字を書きます。例: grep ERROR app.log")
            pattern, files = rest[0], rest[1:]
            if len(files) > 1:
                outputs, code = [], 1
                for name in files:
                    out, found = textcmd.grep(flags, pattern, self._read_input(cmd, [name], None).splitlines(), label=name)
                    if out:
                        outputs.append(out)
                    code = min(code, found)
                return Result("\n".join(outputs), code)
            else:
                out, code = textcmd.grep(flags, pattern, self._read_input(cmd, files, stdin).splitlines(),
                                         label=files[0] if files and "l" in flags else None)
            return Result(out, code)
        if cmd in ("head", "tail"):
            count, from_start, files = textcmd.line_count(rest)
            out, code = textcmd.head_tail(cmd, count, self._read_input(cmd, files, stdin).splitlines(), from_start)
            return Result(out, code)
        if cmd == "wc":
            flags, _, files = textcmd.split_flags(rest, "lwc")
            if len(files) > 1:
                rows = [textcmd.wc(flags, self._read_input(cmd, [name], None), name)[0] for name in files]
                rows.append(textcmd.wc(flags, self._read_input(cmd, files, None), "total")[0])
                return Result("\n".join(rows))
            label = files[0] if len(files) == 1 else None
            out, code = textcmd.wc(flags, self._read_input(cmd, files, stdin), label)
            return Result(out, code)
        if cmd == "sort":
            flags, values, files = textcmd.split_flags(rest, "rnu", with_value="tk")
            return Result(*textcmd.sort(flags, self._read_input(cmd, files, stdin).splitlines(), values))
        if cmd == "uniq":
            flags, _, files = textcmd.split_flags(rest, "c")
            return Result(*textcmd.uniq(flags, self._read_input(cmd, files, stdin).splitlines()))
        flags, values, files = textcmd.split_flags(rest, "", with_value="df")
        return Result(*textcmd.cut(values, self._read_input(cmd, files, stdin).splitlines()))

    def _system_command(self, cmd, rest, admin):
        """環境変数・プロセス・ディスクの模擬。対象外のコマンドなら None。"""
        env = self.progress["env"]
        if cmd == "export":
            if not rest:
                return Result("\n".join(f'declare -x {k}="{v}"' for k, v in sorted(env.items())))
            for item in rest:
                name, sep, value = item.partition("=")
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                    raise TrainingError("変数名は英字・数字・_ で書きます。例: export GREETING=hello")
                env[name] = value if sep else self.progress["shell_vars"].get(name, env.get(name, ""))
                self.progress["shell_vars"].pop(name, None)
            return Result()
        if cmd == "unset" and rest:
            for name in rest:
                env.pop(name, None)
                self.progress["shell_vars"].pop(name, None)
            return Result()
        if cmd == "env" and not rest:
            return Result("\n".join(f"{k}={v}" for k, v in sorted(env.items())))
        if cmd == "printenv":
            if not rest:
                return Result("\n".join(f"{k}={v}" for k, v in sorted(env.items())))
            values = [env[name] for name in rest if name in env]
            return Result("\n".join(values), 0 if len(values) == len(rest) else 1)
        processes = self.progress["processes"]
        if cmd == "ps":
            if rest in (["aux"], ["-ef"], ["-e"], ["ax"]):
                rows = ["USER         PID %CPU %MEM COMMAND"]
                rows += [f"{p['user']:<10} {p['pid']:>5} {p['cpu']:>4.1f} {p['mem']:>4.1f} {p['cmd']}" for p in processes]
                rows.append(f"{'learner':<10} {9999:>5}  0.0  0.0 ps {' '.join(rest)}")
                return Result("\n".join(rows))
            if not rest:
                rows = ["    PID TTY          TIME CMD"]
                rows += [f"{p['pid']:>7} pts/0    00:00:00 {p['cmd'].split()[0].lstrip('-').rsplit('/', 1)[-1]}"
                         for p in processes if p["user"] == "learner"]
                rows.append(f"{9999:>7} pts/0    00:00:00 ps")
                return Result("\n".join(rows))
            raise TrainingError("この練習では ps（自分の端末）と ps aux（すべて）を使えます。")
        if cmd == "pgrep" and len(rest) == 1:
            pids = [str(p["pid"]) for p in processes if rest[0] in p["cmd"]]
            return Result("\n".join(pids), 0 if pids else 1)
        if cmd == "kill":
            return self._kill(rest, admin)
        if cmd == "df" and rest in (["-h"], []):
            return Result("Filesystem      Size  Used Avail Use% Mounted on\n"
                          "/dev/sda1        20G   17G  2.1G  90% /\n"
                          "tmpfs           1.0G     0  1.0G   0% /dev/shm\n"
                          "（訓練用の固定の表示です。実際の PC のディスクは調べていません）")
        if cmd == "free" and rest in (["-h"], []):
            return Result("               total        used        free      shared  buff/cache   available\n"
                          "Mem:           3.8Gi       1.2Gi       1.1Gi        12Mi       1.5Gi       2.4Gi\n"
                          "Swap:          1.0Gi          0B       1.0Gi\n"
                          "（訓練用の固定の表示です）")
        if cmd == "du":
            flags, _, targets = textcmd.split_flags(rest, "sh")
            rows = []
            for name in targets or ["."]:
                path = self.path(name)
                items = [path] if path.is_file() else [path] + [x for x in path.rglob("*") if not x.is_symlink()
                                                                and ".remote" not in x.relative_to(self.root).parts]
                # 本物の du と同じく、ファイルやフォルダは 4K 単位の「ブロック」で数える。
                size = sum(4096 * max(1, -(-x.stat().st_size // 4096)) if x.is_file() else 4096 for x in items)
                rows.append(f"{_human(size) if 'h' in flags else size // 1024}\t{name}")
            return Result("\n".join(rows))
        return None

    def _kill(self, rest, admin):
        signal = "TERM"
        if rest[:1] == ["-s"] and len(rest) > 1:
            signal, rest = rest[1].upper().replace("SIG", ""), rest[2:]
        elif rest and rest[0].startswith("-"):
            if rest[0] not in SIGNALS:
                raise TrainingError("この練習では kill PID（TERM）と kill -9 PID（KILL）を使えます。")
            signal, rest = SIGNALS[rest[0]], rest[1:]
        if not rest or not all(x.isdigit() for x in rest):
            raise TrainingError("kill の後ろに止めたいプロセスの番号（PID）を書きます。番号は ps で調べます。")
        messages, code = [], 0
        for value in rest:
            pid = int(value)
            target = next((p for p in self.progress["processes"] if p["pid"] == pid), None)
            if target is None:
                messages.append(f"bash: kill: ({pid}) - No such process（その番号のプロセスはありません）")
                code = 1
            elif pid in (1, SHELL_PID):
                messages.append(f"kill: ({pid}) - この練習では、システムの起点と自分の端末は止めません。")
                code = 1
            elif target["user"] != "learner" and not admin:
                messages.append(f"bash: kill: ({pid}) - Operation not permitted（ほかのユーザーのプロセスです）")
                code = 1
            elif signal == "TERM" and target.get("ignores_term"):
                continue  # 本物と同じく kill 自体は成功するが、プロセスは終了しない
            else:
                self.progress["processes"].remove(target)
        return Result("\n".join(messages), code)

    def _ssh(self, rest):
        if self.progress["remote"]:
            return Result("ここでは多段接続は扱いません。exit で手元へ戻ってから接続しましょう。", 255)
        port, identity, login, target = "22", None, None, None
        index = 0
        while index < len(rest):
            value = rest[index]
            if len(value) > 2 and value[:2] in ("-p", "-i", "-l"):
                option, argument = value[:2], value[2:]
                if option == "-p":
                    port = argument
                elif option == "-i":
                    identity = argument
                else:
                    login = argument
                index += 1
                continue
            if value in ("-p", "-i", "-l") and index + 1 < len(rest):
                if value == "-p":
                    port = rest[index + 1]
                elif value == "-i":
                    identity = rest[index + 1]
                else:
                    login = rest[index + 1]
                index += 2
            elif not value.startswith("-") and target is None:
                target = value
                index += 1
            else:
                return Result("使い方: ssh [-p ポート] [-i 練習用の鍵] [-l ユーザー] ホスト（またはユーザー@ホスト）", 255)
        if target and "@" in target:
            embedded_login, host = target.split("@", 1)
            if login and login != embedded_login:
                return Result("-l で指定したユーザー名と接続先のユーザー名が一致しません。", 255)
            login = embedded_login
        else:
            host = target
        target = f"{login or 'learner'}@{host}" if host else None
        if target not in ("learner@training-server", "guest@training-server"):
            return Result(f"接続先 '{target}' には接続できません。この教材では learner@training-server（または guest@training-server）だけが模擬接続の相手です。綴りを確認しましょう。実サーバーへの通信は行いません。", 255)
        if port not in ("22", "2222"):
            return Result(f"ssh: connect to host training-server port {port}: Connection refused（模擬）", 255)
        if target.startswith("guest@"):
            return Result("guest@training-server: Permission denied (publickey). ユーザー名と登録した公開鍵を確認しましょう（模擬）。", 255)
        if identity:
            try:
                key = self.path(identity)
                if key.read_text(encoding="utf-8").strip() != "DUMMY-NOT-A-REAL-KEY":
                    return Result("この練習では DUMMY-NOT-A-REAL-KEY という教材用の無効な鍵だけを使います。実際の秘密鍵は入力・コピーしないでください。", 255)
                if self.mode_of(key) & 0o077:
                    return Result("WARNING: UNPROTECTED PRIVATE KEY FILE! 練習用の鍵を chmod 600 で自分だけが読めるようにしましょう。", 255)
            except (TrainingError, OSError):
                return Result("Identity file を読み取れません。鍵の名前と場所を確認しましょう（模擬）。", 255)
        if not self.progress["ssh_known"]:
            self.progress["ssh_pending"] = True
            return Result("The authenticity of host 'training-server' can't be established.\nED25519 key fingerprint is SHA256:TRAINING-NOT-A-REAL-FINGERPRINT\n管理者から別経路で得た指紋と比較し、一致を確認できた場合だけ yes、不明なら no。\nこれは段階学習用の模擬確認です。実際の鍵や接続は使用しません。")
        self.progress.update(remote=True, remote_cwd=".")
        return Result("learner@training-server に模擬接続しました。hostname で接続先を確かめましょう（実通信なし）。")

    def _side_path(self, value, remote):
        original_remote = self.progress["remote"]
        original_cwd = self.progress["remote_cwd"]
        try:
            self.progress["remote"] = remote
            if remote:
                self.progress["remote_cwd"] = "."
            return self.path(value)
        finally:
            self.progress["remote"] = original_remote
            self.progress["remote_cwd"] = original_cwd

    def _scp(self, rest):
        if self.progress["remote"]:
            return Result("この練習では exit で手元の端末に戻り、そこで scp を使います。", 255)
        if rest and rest[0].startswith("-P") and len(rest[0]) > 2:
            rest = ["-P", rest[0][2:], *rest[1:]]
        if len(rest) == 4 and rest[0] == "-P":
            if rest[1] not in ("22", "2222"):
                return Result(f"ssh: connect to host training-server port {rest[1]}: Connection refused（模擬）", 255)
            rest = rest[2:]
        if len(rest) != 2 or not self.progress["ssh_known"]:
            return Result("scp は確認済みの training-server との転送だけを練習します。先に ssh で接続先の指紋を確認しましょう。", 255)
        source_text, dest_text = rest
        source_remote, dest_remote = ":" in source_text, ":" in dest_text
        if source_remote == dest_remote:
            return Result("転送元と転送先の一方だけに learner@training-server: を付けましょう。", 255)
        def split(value, remote):
            if remote:
                host, value = value.split(":", 1)
                if host != "learner@training-server" or not value:
                    raise TrainingError("この練習では learner@training-server のみ使えます。")
            return self._side_path(value, remote)
        try:
            source, dest = split(source_text, source_remote), split(dest_text, dest_remote)
            if not source.is_file():
                return Result("scp: 転送元ファイルがありません。手元とサーバーのどちらにあるか確認しましょう。", 1)
            if dest.is_dir():
                dest = self._side_path((dest_text.split(":", 1)[-1].rstrip("/") + "/" + source.name), dest_remote)
            existed = dest.exists()
            shutil.copyfile(source, dest)
            self.created(dest, existed, self.mode_of(source))
        except (TrainingError, OSError):
            return Result("scp: 転送先の場所と権限を確認しましょう。練習用ホームの外やリンクへは転送できません。", 1)
        return Result("転送しました（模擬）。元のファイルは残ります。実通信は行いません。")

    def _apt(self, rest, admin):
        rest = [arg for arg in rest if arg not in ("-y", "--yes")]
        if rest == ["--version"]:
            return Result("apt 2.7 (LinuxDOJO 訓練用シミュレーター)")
        if not rest:
            return Result("apt: ソフトを追加・削除する道具です。search / show / update / install / remove を練習できます。")
        action = rest[0]
        if action in ("update", "install", "remove") and not admin:
            return Result("E: Permission denied（管理者権限が必要です）。先頭に sudo を付けます。例: sudo apt update\nこの画面の apt は訓練専用で、実際の PC は変更しません。", 100)
        if action == "update" and len(rest) == 1:
            self.progress["apt_updated"] = True
            return Result("取得できるソフトの一覧を更新しました（模擬）。ソフト自体を更新する upgrade とは別です。")
        if action == "search" and len(rest) == 2:
            return Result("\n".join(f"{name} - {desc}" for name, (desc, _) in PACKAGES.items() if rest[1] in name or rest[1] in desc))
        if action == "show" and len(rest) == 2 and rest[1] in PACKAGES:
            name = rest[1]
            desc, version = PACKAGES[name]
            return Result(f"Package: {name}\nVersion: {version}\n説明: {desc}")
        names = [x for x in rest[1:] if x != "-y"]
        if action in ("install", "remove") and names and all(x in PACKAGES for x in names) and len(set(names)) == len(names):
            if action == "install":
                if not self.progress["apt_updated"]:
                    return Result("先に sudo apt update で一覧を更新しましょう（模擬）。", 100)
                for name in names:
                    if name not in self.progress["packages"]:
                        self.progress["packages"].append(name)
                return Result(f"{' '.join(names)} を追加しました（模擬）。実際の PC にはインストールしていません。")
            for name in names:
                if name in self.progress["packages"]:
                    self.progress["packages"].remove(name)
            return Result(f"{' '.join(names)} を削除しました（模擬）。")
        if action in ("install", "remove", "show") and names:
            unknown = next((x for x in names if x not in PACKAGES), names[0])
            return Result(f"E: Unable to locate package {unknown}（この練習で扱えるのは {' / '.join(PACKAGES)} です）", 100)
        raise TrainingError("対応する例: apt search vim / apt show vim / sudo apt update / sudo apt install vim / sudo apt remove vim")


class ShellWord(str):
    """A shell argument with quoting information retained for wildcard expansion."""
    def __new__(cls, value, pattern, has_glob):
        word = super().__new__(cls, value)
        word.glob_pattern, word.has_glob = pattern, has_glob
        return word

    def __getnewargs__(self):
        # copy.deepcopy / pickle が引数なしで再構築しようとして失敗しないようにする。
        return (str(self), self.glob_pattern, self.has_glob)


def shell_operator(word, allowed=("<", ">", ">>", "<<", "|", "||", "&&", ";", "&", "2>")):
    return not isinstance(word, ShellWord) and word in allowed


def shell_words(line):
    """Split a training shell line, distinguishing quoted literals from operators."""
    words, value, pattern = [], [], []
    quote, started, has_glob, index = None, False, False, 0

    def flush():
        nonlocal value, pattern, started, has_glob
        if started:
            words.append(ShellWord("".join(value), "".join(pattern), has_glob))
        value, pattern, started, has_glob = [], [], False, False

    def literal(char):
        value.append(char)
        pattern.append({"*": "[*]", "?": "[?]", "[": "[[]"}.get(char, char))

    while index < len(line):
        char = line[index]
        if char == "\\" and quote != "'":
            if index + 1 == len(line):
                raise TrainingError("バックスラッシュの後ろに文字が必要です。")
            following = line[index + 1]
            if quote == '"' and following not in '$`"\\\n':
                literal(char)
                index += 1
                continue
            literal(following)
            started = True
            index += 2
            continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote == char else char
            started = True
            index += 1
            continue
        if quote is None and char.isspace():
            flush()
        elif quote is None and char in "<>|;&":
            # 2> is a descriptor redirect only when the 2 is unquoted and stands alone.
            descriptor = char == ">" and value == ["2"] and pattern == ["2"]
            if descriptor:
                value, pattern, started, has_glob = [], [], False, False
            flush()
            operator = ("2" if descriptor else "") + char
            if index + 1 < len(line) and line[index + 1] == char:
                operator += char
                index += 1
            words.append(operator)
        else:
            started = True
            if quote:
                literal(char)
            else:
                value.append(char)
                pattern.append(char)
                has_glob = has_glob or char in GLOB_CHARS
        index += 1
    if quote:
        raise TrainingError("引用符を閉じてください。")
    flush()
    return words


def split_pipes(line):
    """引用符の外にある | で区切る。'a|b' のように引用符の中の | は文字として残す。"""
    segments, current, quote, index = [], [], None, 0
    while index < len(line):
        char = line[index]
        if char == "\\" and quote != "'" and index + 1 < len(line):
            current.append(line[index:index + 2])
            index += 2
            continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote == char else char
        elif char == "|" and quote is None:
            if line[index + 1:index + 2] == "|":
                raise TrainingError("|| でつなぐ書き方はここでは扱いません。1つずつ入力しましょう。")
            segments.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    segments.append("".join(current))
    return segments


def split_commands(line):
    """引用符・エスケープを保持し、逐次実行と条件付き実行を分ける。先に全体を検証する。"""
    parts, start, index, quote, connector = [], 0, 0, None, ";"
    while index < len(line):
        char = line[index]
        if char == "\\" and quote != "'":
            index += 2
            continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote else char
        elif quote is None:
            operator = line[index:index + 2]
            if operator not in ("&&", "||"):
                operator = char if char in ";\n&" else ""
            if operator == "&":
                raise TrainingError("模擬端末ではバックグラウンド実行（&）は使えません。; または && で順番に実行できます。")
            if operator:
                command = line[start:index].strip()
                if not command:
                    if char == "\n":
                        index += 1
                        start = index
                        continue
                    raise TrainingError("区切り記号の前後にコマンドを書いてください。")
                parts.append((connector, command))
                connector = ";" if operator == "\n" else operator
                index += len(operator)
                start = index
                continue
        index += 1
    if quote:
        raise TrainingError("引用符を閉じてください。")
    command = line[start:].strip()
    if command:
        parts.append((connector, command))
    elif connector in ("&&", "||"):
        raise TrainingError("&& や || の後ろに実行するコマンドを書いてください。")
    return parts or [(";", line)]


_WHO = {"u": 0o700, "g": 0o070, "o": 0o007}
_PERM = {"r": 0o444, "w": 0o222, "x": 0o111}


def chmod_mode(spec, current):
    """chmod の指定（644 / u+x / go-rw / a=r,u+w など）から新しい権限を計算する。"""
    if re.fullmatch(r"0?[0-7]{3}", spec):
        return int(spec, 8)
    mode = current
    for part in spec.split(","):
        match = re.fullmatch(r"([ugoa]*)([+\-=])([rwx]*)", part)
        if not match:
            raise TrainingError("chmod は 644 のような3桁の数字か、u+x・go-w・a=r のような記号で指定します。")
        who, op, perms = match.groups()
        # 本物では u/g/o を省略すると umask の影響を受ける。この練習では a（全員）として扱う。
        mask = sum(_WHO[w] for w in set(who.replace("a", "ugo") or "ugo"))
        bits = sum(_PERM[x] for x in set(perms)) & mask
        if op == "+":
            mode |= bits
        elif op == "-":
            mode &= ~bits
        else:
            mode = (mode & ~mask) | bits
    return mode


def _human(size):
    """du -h に近い表示。本物と同じく最小単位は K。"""
    size = max(size, 1) / 1024
    for unit in ("K", "M", "G"):
        if size < 1024 or unit == "G":
            return f"{size:.1f}{unit}" if size < 10 else f"{size:.0f}{unit}"
        size /= 1024
    return f"{size:.0f}G"


def lessons(mode):
    from curriculum.beginner_lessons import LESSONS
    return LESSONS[mode]


def selected_mode():
    mode = save.load()["learning"]["mode"]
    if mode == "practice" and not runner.practice_supported():
        # 保存されたモードは変えず、この環境で使える段階へ案内する。
        return next((m for m in GUIDED_MODES if not completed_course(m)), "advanced")
    return mode


def progress_for(mode):
    return save.load()["learning"][mode]


def remember(mode, progress):
    # 別モードの進捗と既存の59問のクリア情報を保持して更新する。
    d = save.load()
    d["learning"][mode] = progress
    save.store(d)


def current_step(mode, progress=None):
    course = lessons(mode)
    progress = progress if progress is not None else progress_for(mode)
    cursor = progress.get("cursor", course[0]["id"])
    step = next((s for s in course if s["id"] == cursor), course[0])
    if not progress.get("reviewing") and step["id"] in progress.get("completed", []):
        index = course.index(step)
        return next((s for s in course[index + 1:] if s["id"] not in progress.get("completed", [])), step)
    return step


def completed_course(mode, progress=None):
    progress = progress if progress is not None else progress_for(mode)
    return {step["id"] for step in lessons(mode)} <= set(progress.get("completed", []))


def answers(step):
    """正解として受け付ける入力例（最初が代表例）。"""
    return [step["command"], *step.get("accept", [])]


PATH_COMMANDS = {"cat", "ls", "cd", "touch", "mkdir", "rmdir", "rm", "cp", "mv", "chmod", "wc", "head", "tail",
                 "sort", "uniq", "cut", "find", "tar", "gzip", "gunzip", "du", "file", "stat", "less", "vim", "vi", "grep", "scp", "getfacl", "crontab", "git"}
# 値を取る指定（その直後の語はファイルではない）
VALUE_OPTIONS = {"-d", "-f", "-n", "-c", "-k", "-t", "-m", "-A", "-B", "-C", "-e", "-name", "-iname", "-type", "-size",
                 "-maxdepth", "-mindepth", "-mtime", "-perm", "-user", "-group"}


def _same_place(typed, answer, terminal):
    def real(word):
        word = "/home/learner" + word[1:] if word == "~" or word.startswith("~/") else word
        return terminal.path(word)
    try:
        return real(typed) == real(answer)
    except (TrainingError, OSError):
        return False


def _same_command(typed, answer, terminal):
    """入力が正解と同じか。./name・~/name・末尾の / など、同じ場所を指す書き方の違いは同じとみなす。"""
    if typed == answer:
        return True
    if terminal is None or len(typed) != len(answer):
        return False
    command, previous, args = None, None, 0
    for t, a in zip(typed, answer):
        if a in ("|", ";", "&&"):
            if t != a:
                return False
            command, previous, args = None, a, 0
            continue
        if command is None:
            command = a
            if t != a:
                return False
        elif not a.startswith("-") and previous not in VALUE_OPTIONS:
            args += 1
            first_grep_word = command == "grep" and args == 1
            if t != a:
                if (first_grep_word or (command not in PATH_COMMANDS and previous not in (">", ">>")) or t.startswith("-")
                        or not (t.startswith(("./", "~/", "/home/learner")) or t.endswith("/")
                                or a.startswith(("./", "~/")) or a.endswith("/"))
                        or not _same_place(t, a, terminal)):
                    return False
        elif t != a:
            return False
        previous = a
    return True


# 値を取る指定の順序が入れ替わっても同じ意味になるコマンド（先頭のオプション群だけ並べ替えて比べる）。
ORDER_FREE_VALUE_FLAGS = {
    "ssh": {"-p", "-i", "-l", "-o", "-J", "-F", "-L", "-R", "-D", "-b", "-c"},
    "scp": {"-P", "-i", "-o", "-F", "-J", "-c", "-l"},
    "rsync": {"-e", "--exclude", "--include", "--port"},
}


# 短いフラグを束ねても分けても同じ意味になるコマンド（-tf と -t -f など）。
CLUSTER_SAFE = {"tar", "ss", "curl", "ls", "rm", "cp", "mv", "grep", "sort", "uniq", "wc", "df", "du", "mkdir",
                "chmod", "head", "tail", "cut", "ps", "netstat", "diff", "cat", "touch", "free", "journalctl"}


def _expand_clusters(words):
    """-tf のように文字だけが束ねられた短いフラグを -t -f に展開する（対象コマンドのみ）。"""
    if not words or words[0] not in CLUSTER_SAFE:
        return words
    out = [words[0]]
    for w in words[1:]:
        if re.fullmatch(r"-[A-Za-z]{2,}", w):
            out.extend("-" + ch for ch in w[1:])
        else:
            out.append(w)
    return out


def _flag_forms(args):
    """先頭側の短いフラグを「分けた形」と「束ねた形」にした引数列（元と同じものは除く）。"""
    forms = []
    split = []
    for a in args:
        if re.fullmatch(r"-[A-Za-z]{2,}", a):
            split.extend("-" + ch for ch in a[1:])
        else:
            split.append(a)
    if split != list(args):
        forms.append(split)
    i = 0
    while i < len(args) and re.fullmatch(r"-[A-Za-z]+", args[i]):
        i += 1
    if i >= 2:
        forms.append(["-" + "".join(a[1:] for a in args[:i]), *args[i:]])
    return forms


def _canonical_options(words):
    """先頭の「-フラグ [値]」群を並べ替えた語の並び。対象外のコマンドはそのまま返す。"""
    words = _expand_clusters(words)
    flags = ORDER_FREE_VALUE_FLAGS.get(words[0]) if words else None
    if not flags:
        return words
    groups, i = [], 1
    while i < len(words) and words[i].startswith("-") and len(words[i]) > 1:
        if words[i] in flags and i + 1 < len(words):
            groups.append((words[i], words[i + 1])); i += 2
        else:
            groups.append((words[i],)); i += 1
    return [words[0], *[w for g in sorted(groups) for w in g], *words[i:]]


def _normalize_connection_form(words):
    """Normalize common SSH/SCP spellings such as `-l user host` and `-P22`."""
    if not words:
        return words
    if words[0] == "sudo":
        return ["sudo", *_normalize_connection_form(words[1:])]
    if words[0] == "kill" and len(words) > 2 and words[1] in ("-TERM", "-15", "-SIGTERM"):
        return ["kill", *words[2:]]
    if words[0] == "apt-get":
        return ["apt", *words[1:]]
    if words[0] not in ("ssh", "scp"):
        return words
    command = words[0]
    value_flags = {"ssh": {"-p", "-i", "-l", "-o", "-J", "-F", "-L", "-R", "-D", "-b", "-c"},
                   "scp": {"-P", "-i", "-o", "-F", "-J", "-c", "-l"}}[command]
    options, operands, login, index = [], [], None, 1
    while index < len(words):
        word = words[index]
        flag = next((item for item in value_flags if word.startswith(item) and word != item), None)
        if flag:
            value = word[len(flag):]
            options.extend((flag, value))
        elif word in value_flags:
            if index + 1 >= len(words):
                return words
            value = words[index + 1]
            if command == "ssh" and word == "-l":
                login = value
            else:
                options.extend((word, value))
            index += 1
        elif word.startswith("-"):
            options.append(word)
        else:
            operands.append(word)
        index += 1
    if command == "ssh":
        if len(operands) != 1:
            return words
        target = operands[0]
        if "@" in target:
            embedded_login, host = target.split("@", 1)
            if login and embedded_login != login:
                return words
            login = embedded_login
        else:
            host = target
        if login:
            target = login + "@" + host
        if "-p" in options:
            pos = options.index("-p")
            if options[pos + 1] == "22":
                del options[pos:pos + 2]
        return [command, *options, target]
    # scp's -P22 and -P 22 are the same syntax. Keep the explicit port, since it
    # affects which server receives the file.
    return [command, *options, *operands]


def matches(line, step, terminal=None):
    try:
        ex_aliases = {":quit": ":q", ":quit!": ":q!", ":write": ":w", ":write!": ":w!",
                      ":writequit": ":wq", ":exit": ":x", ":undo": "u"}
        line = ex_aliases.get(line.strip(), line)
        typed = _normalize_connection_form(shlex.split(line))
        canon = _canonical_options(typed)
        return any(_same_command(typed, _normalize_connection_form(shlex.split(answer)), terminal)
                   or _same_command(canon, _canonical_options(_normalize_connection_form(shlex.split(answer))), terminal)
                   for answer in answers(step))
    except ValueError:
        return False


def guidance_hints(step):
    """助言は任意の段階数。完成した入力例は answer で別に表示する。"""
    hints = step.get("hints")
    if hints is None:
        words = shlex.split(step["command"]) if step["command"] else []
        head = words[0] if words else ""
        hints = ["「やってみよう」をもう一度読みましょう。何を実現したいか → どの道具（コマンド）が合うか、の順に考えます。"
                 "lesson で説明を読み直せます。",
                 f"使う道具は「{head}」です。対象や指定を課題の目的に合わせて考えましょう。"]
    return staged_hints(hints, answers(step), objective=step.get("task", ""), context=step)


def hint_text(step, level):
    """任意長のヒントと、最後の段階かどうかを返す。level は 0 から。"""
    hints = guidance_hints(step)
    if not hints:
        return "追加のヒントはありません。answer で入力例を確認できます（復習対象に追加されます）。", True
    return hints[min(level, len(hints) - 1)], min(level, len(hints) - 1) == len(hints) - 1


def record_assistance(mode, progress, step, answer=False):
    progress.setdefault("assisted", {})[step["id"]] = True
    data = save.load()
    data["learning"][mode] = progress
    if answer:
        save.mark_review(data, mode, step["id"])
    save.store(data)


def expected_code(step):
    return step.get("expected_code", 100 if step["command"] == "apt update" else 0)


def accepted(line, result, step, terminal):
    """課題を達成したか。goal がある課題は、書き方ではなく結果の状態で判定する。"""
    executions = getattr(terminal, "last_execution", []) or [(line, result, {})]
    if step.get("goal") is not None:
        if not any(executed.code == expected_code(step) for _, executed, _ in executions):
            return any(equivalent_output(command, executed, step, terminal)
                       for command, executed, _ in executions)
        if result.code == expected_code(step) and goal_met(step, terminal):
            return True
        # 読み取り操作を最後のイベントで調べる課題も、続けて ls などを実行できる。
        events = terminal.progress.get("command_events", [])
        count = len(getattr(terminal, "last_execution", []))
        last_status = terminal.progress["last_status"]
        try:
            for index in range(max(0, len(events) - count), len(events)):
                if events[index]["code"] != expected_code(step):
                    continue
                terminal.progress["command_events"] = events[:index + 1]
                terminal.progress["last_status"] = events[index]["code"]
                if goal_met(step, terminal):
                    return True
        finally:
            terminal.progress["command_events"] = events
            terminal.progress["last_status"] = last_status
        # 状態の達成を入力例との一致だけで代用しない。読み取り専用の別解のみ比較する。
        return any(equivalent_output(command, executed, step, terminal)
                   for command, executed, _ in executions)
    for command, executed, context in executions:
        if executed.code != expected_code(step):
            if equivalent_output(command, executed, step, terminal):
                return True
            continue
        saved = {key: terminal.progress[key] for key in context}
        try:
            terminal.progress.update(context)
            origin = terminal.progress.get("_lesson_cwd", {})
            same_origin = all(terminal.progress.get(key) == value for key, value in origin.items())
            if ((same_origin or not read_only(command)) and matches(command, step, terminal)
                    or equivalent_output(command, executed, step, terminal)):
                return True
        finally:
            terminal.progress.update(saved)
    return False


def output_digest(output):
    return hashlib.sha256(output.encode("utf-8")).hexdigest()


def count_output(output):
    counts = re.fullmatch(r"\s*(\d+(?:\s+\d+){0,2})(?:\s+\S+)?\s*", output)
    return counts[1].split() if counts else None


def read_only(command, allow_display=False):
    """模擬環境の参照操作だけを再評価する。書換えオプションは許可しない。"""
    readonly = {"cat", "less", "head", "tail", "grep", "wc", "sort", "uniq", "cut", "ls", "find", "pwd",
                "sed", "awk", "stat", "file", "tree", "du", "df", "free", "ps", "pgrep", "whoami",
                "hostname", "uname", "date", "id", "groups", "env", "printenv", "which", "ss", "netstat",
                "who", "w", "last", "getfacl", "ll", "man", "dmesg",
                "getent", "dig", "nslookup", "ping", "traceroute", "lsblk", "lscpu", "lsusb", "lspci", "lsof"}
    try:
        for part in split_pipes(command):
            words = shell_words(part)
            if words[:1] == ["sudo"]:
                words = words[1:]
            if not words or any(shell_operator(w) and w != "<" for w in words):
                return False
            tool, *args = words
            if tool == "sed" and any(w.startswith(("-i", "--in-place")) for w in args):
                return False
            if tool == "sort" and any(w == "--output" or w.startswith(("-o", "--output=")) for w in args):
                return False
            if tool == "find" and any(w in ("-delete", "-exec", "-execdir", "-ok") for w in args):
                return False
            if tool in readonly or allow_display and tool in ("echo", "printf"):
                continue
            if tool == "systemctl" and args and args[0] in ("status", "show", "is-active", "is-enabled", "list-units", "list-unit-files", "cat"):
                continue
            if tool == "journalctl" and not any(w.startswith(("--rotate", "--vacuum", "--flush", "--sync")) for w in args):
                continue
            if tool == "ip" and not any(w in ("add", "del", "delete", "set", "flush", "replace", "change") for w in args):
                continue
            if tool == "apt" and args and args[0] in ("search", "show", "list", "policy", "--version"):
                continue
            if tool == "ufw" and args[:1] == ["status"]:
                continue
            if tool == "umask" and args in ([], ["-S"]):
                continue
            if tool == "visudo" and args in (["-c"], ["--check"]):
                continue
            if tool == "crontab" and args == ["-l"]:
                continue
            if tool == "passwd" and "-S" in args:
                continue
            if tool == "git" and args and args[0] in ("status", "log", "show", "diff", "ls-files", "rev-parse"):
                continue
            if tool == "tar" and any(w == "--list" or w.startswith("-") and "t" in w[1:] and "c" not in w[1:] and "x" not in w[1:] for w in args):
                if not any(w in ("--create", "--extract") or w.startswith("-") and not w.startswith("--") and any(c in w[1:] for c in "cx") for w in args):
                    continue
            if tool == "curl" and not any(w.startswith(("--output", "--remote-name")) or w.startswith("-") and not w.startswith("--") and any(c in w[1:] for c in "oO") for w in args):
                continue
            return False
        return True
    except (TrainingError, ValueError):
        return False


def probe_read(terminal, command, context=None, allow_display=False):
    if not read_only(command, allow_display=allow_display):
        return None
    progress = deepcopy(terminal.progress)
    try:
        if context:
            terminal.progress.update(context)
        return terminal._execute_line(command)
    finally:
        terminal.progress.clear()
        terminal.progress.update(progress)


def listing_view(terminal, args):
    """Describe the paths actually listed, independent of padding and path spelling."""
    flags = "".join(arg[1:] for arg in args if arg.startswith("-"))
    targets = [arg for arg in args if not arg.startswith("-")] or ["."]
    entries, directories, rendered = {}, [], {}
    for target in targets:
        path = terminal.path(target)
        if path.is_dir():
            directories.append(path.relative_to(terminal.active_root).as_posix())
            items = sorted(path.iterdir())
        else:
            items = [path]
        for item in items:
            if item.is_symlink() or item == terminal.root / ".remote":
                continue
            if item.name.startswith(".") and "a" not in flags:
                continue
            key = item.relative_to(terminal.active_root).as_posix()
            entries[key] = [terminal.mode_of(item), item.stat().st_size, item.is_dir()]
            label = item.name + ("/" if item.is_dir() else "")
            if "l" in flags:
                kind = stat.S_IFDIR if item.is_dir() else stat.S_IFREG
                label = f"{stat.filemode(kind | terminal.mode_of(item))} learner {item.stat().st_size:>4} {label}"
            rendered[key] = label
    return {"host": terminal.hostname, "entries": entries, "directories": directories, "rows": rendered,
            "long": "l" in flags, "hidden": "a" in flags}


def listing_satisfies(terminal, actual, example, context=None, historical=False):
    """A broader listing may show a requested file; filtered inventories stay exact."""
    if not actual:
        return False
    progress = deepcopy(terminal.progress)
    try:
        if context:
            terminal.progress.update(context)
        words = shell_words(example)
        if not words or words[0] != "ls" or any(shell_operator(w) for w in words):
            return False
        words = terminal.expand_globs(words)
        if any(w.startswith("-") and not set(w[1:]) <= set("alh") for w in words[1:]):
            return False
        expected = listing_view(terminal, words[1:])
        if (actual["host"] != expected["host"] or expected["long"] and not actual["long"]
                or expected["hidden"] and not actual["hidden"]):
            return False
        wanted, found = expected["entries"], actual["entries"]
        if not wanted:
            return bool(expected["directories"]) and set(expected["directories"]) <= set(actual["directories"])
        if not wanted.keys() <= found.keys():
            return False
        if expected["long"] and not historical and any(found[name] != info for name, info in wanted.items()):
            return False
        # Globs teach selecting *only* the requested names, unlike a single-file inspection.
        if any(getattr(w, "has_glob", True) and GLOB_CHARS & set(w) for w in shell_words(example)):
            return wanted.keys() == found.keys()
        return True
    except (TrainingError, OSError, ValueError, KeyError):
        return False
    finally:
        terminal.progress.clear()
        terminal.progress.update(progress)


def equivalent_output(line, result, step, terminal):
    """読み取りの結果を比較する。参照例の評価で学習者の状態は変更しない。"""
    try:
        if not result.output:
            return False
        # These tasks ask for file metadata. `stat` can display several files
        # at once; additional file blocks must not make the requested file's
        # complete metadata count as a wrong answer.
        metadata_targets = {"basic-14": "archive.txt", "ex-users-16": "report.txt"}
        metadata_target = metadata_targets.get(step.get("id"))
        if metadata_target and read_only(line):
            queried_report = any(
                words and words[0] == "stat" and
                any(w.removeprefix("./") == metadata_target or w in ("*", "*.txt")
                    for w in words[1:] if not w.startswith("-"))
                for words in (shell_words(part) for part in split_pipes(line))
            )
            if queried_report and result.code == expected_code(step):
                blocks = re.split(r"(?m)^  File: ", result.output)
                for block in blocks[1:]:
                    name, _, details = block.partition("\n")
                    if name.removeprefix("./") != metadata_target:
                        continue
                    has_permissions_owner = bool(re.search(
                        r"(?m)^Access: \([0-7]{4}/[-rwx]{10}\)\s+Uid:.*Gid:", details))
                    has_size = bool(re.search(r"(?m)^  Size: \d+", details))
                    has_timestamps = (
                        re.search(r"(?m)^Access: \d{4}-\d{2}-\d{2} .+", details)
                        and re.search(r"(?m)^Modify: \d{4}-\d{2}-\d{2} .+", details)
                        and re.search(r"(?m)^Change: \d{4}-\d{2}-\d{2} .+", details))
                    if has_permissions_owner and has_size and (
                            step.get("id") != "ex-users-16" or has_timestamps):
                        return True
        # basic-17 asks whether script.sh actually has the owner's execute bit.
        # Accept any safe inspection command whose output shows that fact, even
        # when it is not the lesson's example `ls -l script.sh`.
        if step.get("id") == "basic-17" and read_only(line):
            output = result.output
            # A single-file query must name the requested file itself, not a
            # same-named file elsewhere. Directory listings are checked below.
            parts = [shell_words(part) for part in split_pipes(line)]
            queried_script = any(
                words and words[0] in ("stat", "ls") and
                any(w.removeprefix("./") == "script.sh" for w in words[1:] if not w.startswith("-"))
                for words in parts
            )
            names_file = re.search(r"(?:^|[\s/:])script\.sh(?:$|[\s:])", output, re.M)
            executable_mode = re.search(r"(?:^|[\s(])0?[1357][0-7]{2}/-[rwx-]{2}x[rwx-]{6}(?:[)\s])", output)
            # ls -l prints a permission string followed by the filename;
            # stat prints both octal and symbolic modes in Access: (...).
            ls_mode = re.search(r"^-[rwx-]{9}\s+\S+\s+\d+\s+script\.sh$", output, re.M)
            listing = getattr(result, "listing", None)
            target_in_listing = bool(listing and "script.sh" in listing.get("entries", {}))
            stat_mode = False
            if queried_script:
                stripped = output.strip()
                if re.fullmatch(r"-[rwx-]{9}", stripped):
                    stat_mode = stripped[3] == "x"
                elif re.fullmatch(r"0?[0-7]{3}", stripped):
                    stat_mode = int(stripped, 8) & 0o100 != 0
            if names_file and (queried_script or target_in_listing) and (
                executable_mode or (ls_mode and re.search(r"^-[rwx-]{2}x[rwx-]{6}\s", output, re.M))
                or stat_mode
            ):
                return True
            # stat -c %A/%a omits the filename from its output; the exact path
            # operand above ties this permission value to script.sh.
            if queried_script and stat_mode:
                return True
        for answer in answers(step):
            first = shell_words(split_pipes(answer)[0])
            display = bool(first and first[0] in ("echo", "printf"))
            if not read_only(line, allow_display=display):
                continue
            if step.get("required_pipeline") and len(split_pipes(line)) < 2:
                continue
            used = {str(shell_words(part)[0]) for part in split_pipes(line) if shell_words(part)}
            if not set(step.get("required_commands", [])) <= used:
                continue
            context = terminal.progress.get("_lesson_cwd", {})
            listing_words = shell_words(answer)
            if (listing_words and listing_words[0] == "ls"
                    and all(not w.startswith("-") or set(w[1:]) <= set("alh") for w in listing_words[1:])):
                if listing_satisfies(terminal, getattr(result, "listing", None), answer, context):
                    return True
                # Equal text from a different directory is not evidence about the target.
                continue
            expected = probe_read(terminal, answer, context=context, allow_display=display)
            if expected is None:
                continue
            if expected.code != result.code:
                # A final display command changes the pipeline status, while the
                # diagnostic itself still fails with the requested error.
                parts = split_pipes(line)
                first_result = probe_read(terminal, parts[0]) if len(parts) > 1 else None
                if (result.code != 0 or expected.code != expected_code(step) or first_result is None
                        or first_result.code != expected.code or first_result.output != expected.output):
                    continue
            if result.output == expected.output:
                return True
            if shell_words(split_pipes(answer)[-1])[0] == "wc":
                counts, actual = count_output(expected.output), count_output(result.output)
                if counts is not None and counts == actual:
                    return True
    except (TrainingError, OSError, ValueError):
        pass
    return False


def rejection_note(line, result, step):
    """達成にならなかった入力のうち、sudo の有無が原因の場合に直し方を返す（なければ空）。"""
    needs = any(re.search(r"(^|[|;&]\s*)sudo\s", c) for c in "\n".join([step["command"]] if isinstance(step["command"], str) else step["command"]).split("\n"))
    used = re.match(r"\s*sudo(\s|$)", line) is not None
    if used and not needs:
        return "この課題は管理者権限を使いません。sudo を付けずに入力しましょう。"
    if needs and not used and result.code != 0:
        return "この課題は管理者権限が必要です。先頭に sudo を付けて入力しましょう。"
    return ""


def goal_met(step, terminal):
    try:
        return bool(step["goal"](terminal))
    except (TrainingError, OSError, KeyError, TypeError, IndexError):
        return False


def prepare_step(terminal, step, fresh=False):
    """課題の初期状態を用意する。

    editor に continue がある課題は、前の課題から続けて開いている vim の画面（学習者が書いた文）を
    引き継ぐ。reset（fresh=True）では必ず用意し直す。
    """
    if fresh:
        terminal.progress["command_events"] = []
    for key in ("remote", "ssh_known", "ssh_pending", "last_status"):
        if key in step:
            terminal.progress[key] = step[key]
    if "remote_files" in step:
        original_remote = terminal.progress["remote"]
        terminal.progress["remote"] = True
        try:
            for name, content in step["remote_files"].items():
                terminal.restore_file("/home/learner/" + name, content)
        finally:
            terminal.progress["remote"] = original_remote
    # 各課題は教材用の初期ファイルを復元する。学習者の本来のファイルには触れない。
    for name, content in {"welcome.txt": "LinuxDOJOへようこそ！\n", ".memo": "見つけました！\n"}.items():
        terminal.restore_file("/home/learner/" + name, content)
    if "cwd" in step:
        target = terminal.path("/home/learner/" + step["cwd"].lstrip("/"))
        terminal.ensure_directory(target)
        terminal.set_cwd(target.relative_to(terminal.active_root).as_posix())
    for name in step.get("remove", []):
        target = terminal.path(name)
        if target == terminal.active_root or target in terminal.path(".").parents or target == terminal.path("."):
            raise TrainingError("課題の開始場所や練習のルートは削除できません。")
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        terminal.forget_mode(target)
    for name in step.get("dirs", []):
        terminal.ensure_directory(terminal.path(name))
    # 環境変数とプロセスは課題ごとに用意し直す（前の課題で止めたプロセスなどを持ち越さない）。
    terminal.progress["env"] = {**DEFAULT_ENV, **step.get("env", {})}
    terminal.progress["shell_vars"] = {}
    terminal.progress["processes"] = [dict(p) for p in DEFAULT_PROCESSES + step.get("processes", [])]
    if "packages" in step:
        terminal.progress["packages"] = list(step["packages"])
    if "apt_updated" in step:
        terminal.progress["apt_updated"] = step["apt_updated"]
    for name, content in step.get("files", {}).items():
        terminal.restore_file(name, content)
    for name, mode in step.get("modes", {}).items():
        terminal.set_mode(terminal.path(name), mode)
    commands.prepare(terminal, step)
    # 前の課題で学習者が作ったファイルを使う課題。なければ代わりの内容を用意する。
    for name, content in step.get("initial_files", {}).items():
        if not terminal.path(name).is_file():
            terminal.restore_file(name, content)
    preset = step.get("editor")
    current = terminal.progress.get("editor")
    if preset is None:
        terminal.progress["editor"] = None
    elif (fresh or not preset.get("continue") or not current or current["name"] != preset["file"]
          or current["mode"] != preset.get("mode", "normal") or ("goal" in step and goal_met(step, terminal))):
        # 続きの画面でも、この課題の目的がもう済んでいるなら（復習のやり直しなど）最初から用意する。
        state = {k: v for k, v in preset.items() if k not in ("file", "lines", "continue")}
        if state.get("mode") == "insert":
            state.setdefault("insert_at", len(preset.get("lines", [])))
        terminal.open_editor(preset["file"], lines=preset.get("lines"), **state)
    terminal.progress["_lesson_cwd"] = {key: terminal.progress[key] for key in ("cwd", "remote_cwd", "remote")}


@contextmanager
def tab_completion(terminal):
    """段階学習の input() でも、模擬端末内の候補を常時使う。"""
    try:
        import readline
    except ImportError:
        yield
        return
    previous, delimiters = readline.get_completer(), readline.get_completer_delims()

    def complete(text, state):
        line = readline.get_line_buffer()[:readline.get_endidx()]
        _, candidates = terminal.complete(line)
        return candidates[state] if state < len(candidates) else None

    readline.set_completer_delims(" \t\n")
    readline.set_completer(complete)
    readline.parse_and_bind("bind ^I rl_complete" if "libedit" in (readline.__doc__ or "") else "tab: complete")
    try:
        yield
    finally:
        readline.set_completer(previous)
        readline.set_completer_delims(delimiters)


def play(mode, start=None):
    course = lessons(mode)
    progress = progress_for(mode)
    if start is not None:
        progress["cursor"] = course[start]["id"]
        progress["reviewing"] = True
        # 復習でも同じ開始位置で練習できるよう、課題側の開始場所を使う。
        progress["cwd"] = "."
        progress.setdefault("assisted", {}).pop(course[start]["id"], None)
    terminal = Terminal(runner.WORKSPACE / ("learning_" + mode), progress)
    step = current_step(mode, progress)
    index = course.index(step)
    while index < len(course):
        step = course[index]
        progress["cursor"] = step["id"]
        prepare_step(terminal, step)
        remember(mode, progress)
        where = ui.c(f"{MODE_NAMES[mode]}  {index + 1} / {len(course)}"
                     + (f"   {step['unit']}" if step.get("unit") else ""), "dim")
        title = ui.c(step["title"], "bold", "accent")
        task = ui.c("やってみよう", "bold", "accent") + ": " + step["task"]
        header = [where, title, "", *step["explanation"].splitlines(), "", task]
        with ui.QuestionScreen(header, summary=[where, title, task]) as screen, tab_completion(terminal):
            if mode == "intro" and index < INTRO_SHOWN_ANSWERS:
                print("\n  入力するコマンド: " + ui.c(step["command"], "bold", "accent"))
            elif mode == "intro":
                print("\n  答えは書いてありません。まず自分で考えて入力してみましょう。")
            print(ui.c("\n  訓練用の模擬ターミナルです。実際の sudo・apt・シェルは実行しません。", "dim"))
            print(ui.footer(("hint", "ヒント"), ("answer", "答え"), ("lesson", "説明"), ("reset", "復元"), ("menu", "保存して戻る")))
            hint_level = 0
            if terminal.progress.get("editor"):
                print("\n" + vim_sim.render(terminal.progress["editor"]))
            while True:
                screen.refresh()
                try:
                    raw = input("\n " + terminal.prompt_text())
                except (EOFError, KeyboardInterrupt):
                    remember(mode, progress)
                    return
                line = raw.strip()
                in_editor = bool(terminal.progress.get("editor"))
                if line == "menu" or (not in_editor and (line == "quit" or (line == "exit" and not terminal.progress["remote"]))):
                    remember(mode, progress)
                    return
                if line == "hint" or (not in_editor and line == "help"):
                    record_assistance(mode, progress, step)
                    text, last = hint_text(step, hint_level)
                    print(f"  {ui.c(ui.HINT, 'bold', 'accent')} {hint_level + 1}: {text}")
                    print("  （もう一度 hint で次のヒント）" if not last else "  （最後のヒントです。answer で入力例を見ると復習対象に追加されます）")
                    hint_level += 1
                    continue
                if line == "answer":
                    record_assistance(mode, progress, step, answer=True)
                    print("  入力例: " + " / ".join(answers(step)[:3]))
                    print("  復習対象に追加しました。reset 後、ヒントや答えを使わずに解くと復習対象から外れます。")
                    continue
                if line == "lesson" or (not in_editor and line == "mission"):
                    print(step["explanation"] + "\nやってみよう: " + step["task"])
                    continue
                if line == "reset":
                    prepare_step(terminal, step, fresh=True)
                    progress.setdefault("assisted", {}).pop(step["id"], None)
                    remember(mode, progress)
                    print("課題のファイルと開始場所を復元しました。もう一度試せます。")
                    continue
                # vim の入力モードでは先頭の空白も文字として残す。
                result = terminal.execute(raw.rstrip("\r") if in_editor else line)
                if result.output:
                    print(result.output)
                remember(mode, progress)
                if not accepted(line, result, step, terminal):
                    note = rejection_note(line, result, step)
                    if note and not in_editor:
                        print("  " + note)
                    elif result.code == 0 and not in_editor:
                        print("  実行できました。今回の課題も試しましょう。hint で手がかりを見られます。")
                    continue
                print("\n" + ui.status_line("ok", "できました！", step["success"]))
                others = [answer for answer in answers(step) if not matches(line, {"command": answer})]
                if others:
                    print("  ほかの書き方でも正解です: " + " / ".join(others))
                completed = progress.setdefault("completed", [])
                if step["id"] not in completed:
                    completed.append(step["id"])
                index += 1
                progress["cursor"] = course[index]["id"] if index < len(course) else step["id"]
                if index == len(course):
                    progress["reviewing"] = False
                remember(mode, progress)
                d = save.load()
                save.finish_review(d, mode, step["id"], assisted=progress.get("assisted", {}).get(step["id"], False))
                reward = save.record_activity(d, mode + ":" + step["id"])
                save.store(d)
                if reward["earned"]:
                    print(ui.c(f"  +{reward['earned']} XP", "bold", "accent"))
                print(ui.c("  " + save.activity_line(d), "dim"))
                try:
                    nxt = "次の練習へ" if index < len(course) else "学習の締めくくりへ"
                    print("\n" + ui.footer(("Enter", nxt), ("menu", "保存してメニューへ")))
                    choice = input(ui.c("\n  > ", "bold", "accent")).strip().lower()
                except (EOFError, KeyboardInterrupt):
                    return
                if choice in ("menu", "q", "exit"):
                    return
                break
    print(ui.box([f"{MODE_NAMES[mode]}を最後まで学習しました！", "何度でもレッスン選択から復習できます。",
                  "はじめて → 基礎練習 → 応用練習 → 達人 → 実践 の順に進めます。", "総合復習の「課題まつり」で、手本なしの力試しもできます。", "メインメニューの [7] モード選択で切り替えましょう。"], title="COMPLETE", color="ok"))
    try:
        input("Enter でメインメニューへ戻る > ")
    except (EOFError, KeyboardInterrupt):
        pass


def lesson_select(mode):
    page = 0
    review_only = False
    while True:
        ui.clear()
        progress = progress_for(mode)
        course = lessons(mode)
        completed = set(progress.get("completed", []))
        review = set(save.review_ids(save.load(), mode))
        nxt = next((s["id"] for s in course if s["id"] not in completed), None)
        print(ui.header([MODE_NAMES[mode], "レッスン選択"],
                        f"{ui.progress_bar(len(completed & {s['id'] for s in course}) / len(course), 8)} "
                        f"{len(completed & {s['id'] for s in course})}/{len(course)} レッスン"))
        print("\n  " + ui.c("復習に減点はありません。", "dim"))
        rows, unit = [], None
        for index, step in enumerate(course, 1):
            if review_only and step["id"] not in review:
                continue
            if step.get("unit") and step["unit"] != unit:
                unit = step["unit"]
                members = [s["id"] for s in course if s.get("unit") == unit]
                done = len(set(members) & completed)
                rows.append(ui.rule(f"{unit}  {done}/{len(members)}"))
            mark = (ui.c(ui.DONE, "green", "bold") if step["id"] in completed
                    else ui.c(ui.NEXT, "bold", "accent") if step["id"] == nxt else ui.c(ui.TODO, "dim"))
            label = step["title"] + (" [復習対象]" if step["id"] in review else "")
            rows.append(f" {mark} {ui.pad(ui.c(f'[{index}]', 'bold', 'accent'), 5)}{ui.clip(label, ui.term_width() - 14)}")
        if review_only and not rows:
            rows.append("  復習対象はありません。")
        size = max(6, ui.term_rows() - 9)
        pages = -(-len(rows) // size)
        page = max(0, min(page, pages - 1))
        print()
        for row in rows[page * size:(page + 1) * size]:
            print(row)
        print()
        keys = [("番号", "復習"), ("r", "全件表示" if review_only else f"復習対象 ({len(review)})"), ("Enter", "復習を始める" if review_only else "続きから"), ("b", "戻る")]
        if pages > 1:
            keys.insert(2, (f"n / p", f"ページ送り ({page + 1}/{pages})"))
        print(ui.footer(*keys))
        print(ui.take_flash(), end="")
        try:
            value = input(ui.c("\n  > ", "bold", "accent")).strip()
        except (EOFError, KeyboardInterrupt):
            return
        if value in ("b", "q"):
            return
        if value == "r":
            review_only = not review_only
            page = 0
            continue
        if value in ("n", "p") and pages > 1:
            page = (page + (1 if value == "n" else -1)) % pages
            continue
        if value == "":
            if review_only:
                first = next((i for i, step in enumerate(course) if step["id"] in review), None)
                if first is not None:
                    play(mode, first)
            else:
                play(mode)
        elif value.isdigit() and 1 <= int(value) <= len(course):
            play(mode, int(value) - 1)
        else:
            ui.invalid_choice(value, f"1〜{len(course)} の番号、Enter、b")
