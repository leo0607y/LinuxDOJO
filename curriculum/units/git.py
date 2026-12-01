# Copyright (c) 2026 leo0607y
"""達人モードのユニット：git で変更の履歴を残す（模擬の git。実際の git は動かさない）。"""
import shlex

from curriculum.lesson_kit import at_lesson_start, lesson
from engine.commands.git import find_repo, head_id, history, ignore_rules, is_ignored, scan, state, tree_of

UNIT_TITLE = "git で変更の履歴を残す"
ORDER = 50

URL = "https://example.com/team/sample-repo.git"


def G(*ops, identity=True):
    return {"identity": identity, "ops": list(ops)}


def goal(check):
    """現在のリポジトリを調べる判定。リポジトリの外などで例外になったら未達成。"""
    def run(t):
        try:
            key, repo = find_repo(t)
            return bool(check(t, repo))
        except Exception:
            return False
    return run


def refused_fast_forward(target):
    """Require the actual merge refusal, rather than one exact option spelling."""
    def check(terminal):
        for line, result, _ in getattr(terminal, "last_execution", []):
            try:
                words = shlex.split(line)
            except ValueError:
                continue
            if words[:2] != ["git", "merge"]:
                continue
            operands = [word for word in words[2:] if word not in ("--ff-only", "--ff")]
            if (operands == [target] and result.code == 128
                    and "fatal: Not possible to fast-forward, aborting." in result.output):
                return True
        return False
    return check


def messages(repo):
    return [repo["commits"][c]["msg"] for c in history(repo, head_id(repo))]


def repo_at(t, key):
    return state(t)["repos"].get(key)


BASE = {"hello.txt": "Hello, Git!\n"}
HISTORY = [{"init": True},
           {"commit": "Add README", "files": {"README.md": "# demo\n"}},
           {"commit": "Add hello", "files": {"hello.txt": "Hello, Git!\n"}},
           {"commit": "Add notes", "files": {"notes.txt": "memo\n"}}]
FEATURE = [{"init": True}, {"commit": "Add hello", "files": BASE}, {"branch": "feature"},
           {"commit": "Add login page", "files": {"login.html": "<h1>login</h1>\n"}}, {"switch": "main"}]

LESSONS = [
    lesson("ex-git-01", "git の版を確かめる",
           "git は、ファイルの変更を「いつ・誰が・何のために」変えたか記録していく道具です（バージョン管理）。"
           "チーム開発や個人の設定ファイル管理など、現場の標準です。\nまず、入っているかと版を確かめるのが定番です。道具の名前の後ろに、版を表す長いオプションを付けます。",
           "git が使えるか、版の情報を表示して確かめましょう。", "git --version",
           "git version 2.43.0 と出ました。この版は Ubuntu 24.04 に入っているものと同じです。",
           accept=["git version"], cwd="proj", packages=["git"], git=G(),
           hints=["道具が入っているか確かめる定番は、「版を表示させる」ことです。",
                  "道具は git です。版を表すオプションは、ハイフン2つの英単語です。",
                  "入力例: git --version"]),
    lesson("ex-git-02", "名前を登録する（config）",
           "コミット（履歴の1回分の記録）には、作者の名前とメールアドレスが残ります。最初に一度だけ登録します。"
           "設定を扱うのは config サブコマンドで、--global を付けると「このユーザー全体の設定」になります。\n"
           "設定名は「user.name」（名前）と「user.email」（メール）です。",
           "あなたの名前（例: Taro Yamada）を、ユーザー全体の設定として git に登録しましょう。",
           'git config --global user.name "Taro Yamada"',
           "登録できました。~/.gitconfig に保存され、以後すべてのリポジトリで使われます。",
           accept=['git config --global user.name Taro'],
           cwd="proj", git=G(identity=False),
           goal=lambda t: bool(state(t)["config"].get("user.name")),
           hints=["設定を書き込む機能は、設定を意味する英単語のサブコマンドです。ユーザー全体なら「全体」を意味するオプションも付けます。",
                  "git の config に --global を付け、設定名 user.name と、値（名前）を並べます。空白を含む値は引用符で囲みます。",
                  '入力例: git config --global user.name "Taro Yamada"']),
    lesson("ex-git-03", "メールアドレスを登録する",
           "名前に続いて、メールアドレスも登録します。コミットの作者欄に「名前 <メール>」の形で残ります。\n"
           "実在のアドレスでなくても動きますが、GitHub などと連携するときは同じアドレスを使います。この練習では example.com のアドレスにしましょう。",
           "メールアドレス learner@example.com を、ユーザー全体の設定として登録しましょう。",
           "git config --global user.email learner@example.com",
           "名前とメールがそろい、コミットできる準備が整いました。",
           cwd="proj", git=G({"config": {"user.name": "Learner"}}, identity=False),
           goal=lambda t: state(t)["config"].get("user.email") == "learner@example.com",
           hints=["さっき名前を登録したときと同じ仕組みです。設定名だけ変わります。",
                  "git config --global の後ろに、メール用の設定名（user. のあとが email）と値を並べます。",
                  "入力例: git config --global user.email learner@example.com"]),
    lesson("ex-git-04", "登録内容を確認する",
           "設定が正しく入ったかは、一覧で確認できます。--list（短縮形 -l）は、いま有効な設定を「名前=値」の形で全部表示します。\n"
           "ユーザー全体の設定だけを見たいときは --global も付けます。",
           "登録済みの設定をすべて一覧表示しましょう。", "git config --list",
           "user.name と user.email が見えました。設定を間違えたときは、同じ名前でもう一度設定すれば上書きできます。",
           accept=["git config -l", "git config --global --list", "git config --global -l"],
           cwd="proj", git=G(),
           hints=["設定の「一覧」を出したいのです。config サブコマンドに、一覧を意味するオプションを付けます。",
                  "git config に、list を意味する長いオプション（ハイフン2つ）を付けます。",
                  "入力例: git config --list"]),
    lesson("ex-git-05", "設定を1つだけ読む",
           "一覧は長くなりがちです。知りたい設定名を1つだけ指定すると、その値だけが出ます。スクリプトの中でも、よくこの形で値を取り出します。",
           "登録されているメールアドレスだけを表示しましょう。", "git config user.email",
           "値だけが表示されました。設定名を覚えておけば、一覧を探さなくて済みます。",
           accept=["git config --get user.email", "git config --global user.email", "git config --global --get user.email"],
           cwd="proj", git=G(),
           hints=["設定の「読み取り」は、値を渡さず、設定名だけを渡します。",
                  "config サブコマンドに、メール用の設定名だけを渡します。",
                  "入力例: git config user.email"]),
    lesson("ex-git-06", "リポジトリを作る（init）",
           "履歴を記録する場所を「リポジトリ」と呼びます。フォルダの中に隠しフォルダ .git ができ、履歴はすべてそこに入ります。"
           "既存のフォルダを管理対象にするには、そのフォルダの中で init サブコマンドを実行します。",
           '現在のディレクトリを、Git のリポジトリにしましょう。', "git init",
           "Initialized empty Git repository と出て、.git フォルダができました。ここから履歴を残せます。",
           accept=["git init ."], cwd="proj", git=G(),
           goal=lambda t: t.cwd in state(t)["repos"],
           hints=["フォルダを「履歴を残せる状態」に初期化したいのです。初期化を意味する英単語のサブコマンドがあります。",
                  "git の後ろに、init（initialize の略）と付けます。場所を指定しなければ今のフォルダが対象です。",
                  "入力例: git init"]),
    lesson("ex-git-07", "新しいフォルダごとリポジトリにする",
           "init の後ろにフォルダ名を付けると、そのフォルダを新しく作って、同時にリポジトリにしてくれます。新規プロジェクトの開始に便利です。",
           '現在のディレクトリの中に notes ディレクトリを新しく作り、その中をGitリポジトリにしましょう。', "git init notes",
           "notes フォルダと、その中の .git ができました。",
           accept=["git init ./notes"], cwd="proj", git=G(),
           goal=lambda t: "proj/notes" in state(t)["repos"],
           hints=["フォルダを先に作る必要はありません。初期化の道具に、作りたいフォルダ名を渡せます。",
                  "git init の後ろに、フォルダの名前を1つ書きます。",
                  "入力例: git init notes"]),
    lesson("ex-git-08", "最初のブランチ名を決める",
           "ブランチは「履歴の流れ」の名前です。最初のブランチ名は、既定では main です。"
           "プロジェクトの方針で変えたいときは、init のときに指定できます。オプション名は「初期ブランチ」を意味する英語です（短縮形 -b もあります）。",
           "最初のブランチの名前を trunk にして、このフォルダをリポジトリにしましょう。", "git init -b trunk",
           "ブランチ名が trunk のリポジトリができました。あとから変える方法は、このユニットの後半で学びます。",
           accept=["git init --initial-branch=trunk", "git init --initial-branch trunk", "git init -b trunk ."],
           cwd="proj", git=G(),
           goal=lambda t: t.cwd in state(t)["repos"] and state(t)["repos"][t.cwd]["head"] == "trunk",
           hints=["init には、最初に作るブランチの名前を指定するオプションがあります。",
                  "git init に、ブランチ（branch）の頭文字のオプション -b と名前を続けます。",
                  "入力例: git init -b trunk"]),
    lesson("ex-git-09", ".git の正体を見る",
           "リポジトリの本体は、隠しフォルダ .git です。これを消すと履歴もなくなります。名前が . で始まるファイルは、通常の一覧では出ません。\n"
           "一覧に隠しファイルも含めるオプションを使って、確かめてみましょう。",
           "隠しファイルも含めて、フォルダの中身を表示しましょう。", "ls -a",
           ".git が見えました。ふだんは触らず、必ず git のコマンド経由で操作します。",
           accept=["ls -la", "ls -al"], cwd="proj", git=G({"init": True}),
           hints=["隠しファイルは、通常の一覧では省略されています。一覧表示の道具に、「すべて」を意味するオプションを付けます。",
                  "ls に、all の頭文字のオプションを付けます。",
                  "入力例: ls -a"]),
    lesson("ex-git-10", "いまの状態を見る（status）",
           "git で最も使うのが status サブコマンドです。「どのファイルが新しいか、変更されたか、記録待ちか」を一覧にして教えてくれます。"
           "迷ったらまずこれを実行する、と覚えましょう。\nまだ git が見ていないファイルは Untracked files（未追跡）と表示されます。",
           "リポジトリの現在の状態を表示しましょう。", "git status",
           "Untracked files に hello.txt と notes.txt が出ました。まだ履歴に入れていないという意味です。",
           accept=["git status -s", "git status --short"], cwd="proj",
           git=G({"init": True}, {"write": {"hello.txt": "Hello, Git!\n", "notes.txt": "memo\n"}}),
           hints=["「いまどうなっているか」を教えてくれる機能は、状態を意味する英単語のサブコマンドです。",
                  "git の後ろに、状態を意味する英語（status）を付けます。オプションなしで使えます。",
                  "入力例: git status"]),
    lesson("ex-git-11", "記録する対象に選ぶ（add）",
           "git は、コミットの前に「次の記録に入れるファイル」を選ぶ場所（ステージ、またはインデックス）を挟みます。"
           "add サブコマンドでファイルをステージに載せます。\nこの仕組みのおかげで、「関係のない変更は別のコミットにする」ことができます。",
           'hello.txt だけをステージに追加しましょう。notes.txt は追加しません。', "git add hello.txt",
           "hello.txt が Changes to be committed に移りました。notes.txt はまだ未追跡のままです。",
           cwd="proj", git=G({"init": True}, {"write": {"hello.txt": "Hello, Git!\n", "notes.txt": "memo\n"}}),
           goal=goal(lambda t, r: "hello.txt" in r["index"] and "notes.txt" not in r["index"]),
           hints=["コミットの前に、「どのファイルを記録に入れるか」を選ぶ操作が必要です。追加を意味する英単語のサブコマンドです。",
                  'ls -a や git status で対象の名前と状態を確かめます。git add の後ろに、選びたいファイル名を1つだけ書きます。',
                  "入力例: git add hello.txt"]),
    lesson("ex-git-12", "最初のコミット",
           "ステージしたものを履歴に確定するのが commit です。コミットには必ずメッセージ（何のための変更か）を付けます。"
           "-m に続けてメッセージを書くと、エディタを開かずに済みます。空白を含むメッセージは引用符で囲みます。\n"
           "メッセージは「あとで履歴だけ読んでも内容が分かる」ように書くのがコツです。",
           "ステージ済みの内容を、メッセージ「Add hello.txt」でコミットしましょう。", 'git commit -m "Add hello.txt"',
           "[main (root-commit) ...] と出ました。root-commit は「最初のコミット」の印です。",
           accept=["git commit -m 'Add hello.txt'", 'git commit --message="Add hello.txt"'], cwd="proj",
           git=G({"init": True}, {"write": BASE}, {"stage": True}),
           goal=goal(lambda t, r: head_id(r) and messages(r) == ["Add hello.txt"]),
           hints=["ステージしたものを履歴に確定する機能は、「コミットする」を意味する英単語のサブコマンドです。メッセージも必要です。",
                  "git commit に、メッセージ（message）の頭文字のオプション -m を付け、その後ろに引用符で囲んだ文を渡します。",
                  '入力例: git commit -m "Add hello.txt"']),
    lesson("ex-git-13", "コミットしようとして断られる",
           "名前とメールが未登録だと、git はコミットを断ります（誰の変更か記録できないため）。本番でも初回によく遭遇するエラーです。\n"
           "メッセージにはエラーの直し方が書いてあるので、読む習慣を付けましょう。",
           "名前とメールが未登録の状態で、メッセージ「First」でコミットを試し、エラーを確かめましょう。",
           'git commit -m "First"',
           "Author identity unknown と出ました。config で user.name と user.email を登録すれば解決します。",
           accept=["git commit -m First"], expected_code=128, cwd="proj",
           git=G({"init": True}, {"write": BASE}, {"stage": True}, identity=False),
           hints=["エラーを実際に出してみる課題です。ふつうにコミットを試みるだけで構いません。",
                  "git commit に -m とメッセージを付けます。メッセージは何でも構いません。",
                  ' 入力例: git commit -m "First"'.strip()]),
    lesson("ex-git-14", "まとめて add する",
           "ファイルが多いとき、1つずつ add するのは大変です。「いまのフォルダ以下すべて」を意味する記号（ドット1つ）や、"
           "「すべての変更」を意味するオプション（-A / --all）で、一度に載せられます。\n"
           ".gitignore で無視しているファイルは、まとめて載せても入りません（後の課題で扱います）。",
           'いま居るフォルダの未追跡ファイル3つを、まとめてステージに載せましょう。', "git add .",
           "3つとも Changes to be committed に入りました。",
           accept=["git add -A", "git add --all", "git add a.txt b.txt c.txt", "git add *.txt"], cwd="proj",
           git=G({"init": True}, {"write": {"a.txt": "a\n", "b.txt": "b\n", "c.txt": "c\n"}}),
           goal=goal(lambda t, r: set(r["index"]) == {"a.txt", "b.txt", "c.txt"}),
           hints=["全部を1つずつ指定する代わりに、「ここ全部」を意味する書き方があります。",
                  "git add の後ろに、現在のフォルダ全体を表す記号（ドット1つ）を書きます。",
                  "入力例: git add ."]),
    lesson("ex-git-15", "変更を短く一覧する",
           "status は丁寧な反面、行数が多めです。--short（-s）を付けると1ファイル1行になります。左の2文字が状態の記号です。\n"
           "左（ステージ側）と右（作業フォルダ側）の2列があり、A は追加、M は変更、?? は未追跡を表します。",
           "リポジトリの状態を、1ファイル1行の短い形式で表示しましょう。", "git status -s",
           "A や M などの記号が見えました。コミット前の確認に、短い形式を好む人は多いです。",
           accept=["git status --short", "git status -sb"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"write": {"hello.txt": "Hello, Git!\nSecond line\n", "new.txt": "n\n"}}),
           hints=["状態表示にも、出力を短くするオプションがあります。「短い」を意味する英単語です。",
                  "git status に、short の頭文字のオプションを付けます。",
                  "入力例: git status -s"]),
    lesson("ex-git-16", "何が変わったか行単位で見る（diff）",
           "status は「どのファイルが」変わったかを、diff は「どの行が」どう変わったかを教えます。"
           "オプションなしなら、作業フォルダの変更のうち、まだステージしていない分を表示します。\n"
           "- で始まる行は消えた行、+ で始まる行は増えた行です。",
           '作業中の変更内容を、行単位の差分で表示しましょう。', "git diff",
           "追加された行が + で見えました。コミットの前に差分を読むと、余計な変更の混入に気づけます。",
           accept=["git diff hello.txt"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"write": {"hello.txt": "Hello, Git!\nSecond line\n"}}),
           hints=["「差」を意味する英単語の短縮形のサブコマンドがあります。",
                  "git の後ろに、差分（difference）の先頭4文字を付けます。",
                  "入力例: git diff"]),
    lesson("ex-git-17", "ステージ済みの差分を見る",
           "いったん add すると、git diff には何も出なくなります（ステージ済みは比較対象が変わるため）。"
           "「次のコミットに入る内容」を見たいときは、ステージ済みを意味するオプションを付けます。\n"
           "オプション名は --staged（別名 --cached）です。",
           "ステージ済みの変更（次のコミットに入る内容）を、差分で表示しましょう。", "git diff --staged",
           "ステージした分の差分が出ました。コミット直前の最終確認の定番です。",
           accept=["git diff --cached"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE},
                 {"write": {"hello.txt": "Hello, Git!\nSecond line\n"}}, {"stage": ["hello.txt"]}),
           hints=["diff の既定は「ステージ前」の差分でした。ステージ後を見るには、切り替えるオプションが要ります。",
                  "git diff に、「ステージ済み」を意味する長いオプション（ハイフン2つ、staged）を付けます。",
                  "入力例: git diff --staged"]),
    lesson("ex-git-18", "変更したファイルをまとめてコミット",
           "すでに追跡しているファイルの変更なら、add を省いて「追跡中の変更を全部ステージしてコミット」できます。"
           "-a（all）と -m を合わせて -am と書く人が多いです。\n"
           "ただし新しいファイル（未追跡）は含まれないので注意しましょう。",
           '追跡中の hello.txt の変更を、「Update greeting」というメッセージでコミットしましょう。', 'git commit -am "Update greeting"',
           "コミットできました。add を省ける近道ですが、何を含めるか把握してから使いましょう。",
           accept=['git commit -a -m "Update greeting"', "git commit -am 'Update greeting'"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"write": {"hello.txt": "Hello, Git!\nSecond line\n"}}),
           goal=goal(lambda t, r: messages(r) == ["Update greeting", "Add hello"]),
           hints=["追跡中のファイルの変更は、ステージを経由せずにコミットできる近道があります。",
                  '記録には git のコミット機能を使います。追跡中の変更をまとめて含める指定と、記録するメッセージの指定が必要です。',
                  '入力例: git commit -am "Update greeting"']),
    lesson("ex-git-19", "履歴を読む（log）",
           "log サブコマンドは、コミットの履歴を新しい順に表示します。それぞれのコミットには、40桁の識別子（ハッシュ）、作者、日時、メッセージが付きます。\n"
           "括弧の中の (HEAD -> main) は、「いま main ブランチの先頭にいる」という意味です。",
           "このリポジトリの履歴を表示しましょう。", "git log",
           "3つのコミットが新しい順に出ました。識別子は、コミットを指す名前として他のコマンドに渡せます。",
           cwd="proj", git=G(*HISTORY),
           hints=["「記録」を意味する英単語のサブコマンドで、履歴を読めます。",
                  "git の後ろに、丸太・記録を意味する短い英単語（3文字）を付けます。",
                  "入力例: git log"]),
    lesson("ex-git-20", "履歴を1行ずつ見る",
           "log は情報が多く、長くなります。--oneline を付けると、「短縮した識別子（7桁）＋メッセージ」の1行にまとまります。"
           "履歴を俯瞰するときに最も使われる形です。",
           "履歴を、1コミット1行の短い形式で表示しましょう。", "git log --oneline",
           "1行ずつ並びました。メッセージを分かりやすく書く意味が実感できたでしょう。",
           accept=["git log --oneline --graph", "git log --graph --oneline"], cwd="proj", git=G(*HISTORY),
           hints=["log にも、出力を短くするオプションがあります。「1行」を意味する英語です。",
                  "git log に、oneline という長いオプション（ハイフン2つ）を付けます。",
                  "入力例: git log --oneline"]),
    lesson("ex-git-21", "最新の2件だけ見る",
           "履歴が長いプロジェクトでは、直近だけ見れば十分なことがほとんどです。-n 数字（または -数字）で、表示する件数を絞れます。",
           "履歴を、1行表示で新しい方から2件だけ表示しましょう。", "git log --oneline -n 2",
           "最新の2件だけが出ました。",
           accept=["git log --oneline -2", "git log -n 2 --oneline", "git log -2 --oneline", "git log --oneline --max-count=2"],
           cwd="proj", git=G(*HISTORY),
           hints=["log の出力を「件数で絞る」オプションと、「1行」にするオプションを組み合わせます。",
                  "git log に --oneline と、件数を指定する -n（number の頭文字）を付け、数字を続けます。",
                  "入力例: git log --oneline -n 2"]),
    lesson("ex-git-22", "コミットの中身を見る（show）",
           "show サブコマンドは、指定したコミットのメッセージと、そのコミットで何が変わったかの差分を表示します。"
           "指定を省略すると、いちばん新しいコミットが対象です。",
           "いちばん新しいコミットの内容（メッセージと差分）を表示しましょう。", "git show",
           "最新コミットのメッセージと差分がまとめて出ました。",
           accept=["git show HEAD"], cwd="proj", git=G(*HISTORY),
           hints=["「見せる」を意味する英単語のサブコマンドが、コミット1件の詳細を表示します。",
                  "git の後ろに、show と付けます。対象を省略すると最新です。",
                  "入力例: git show"]),
    lesson("ex-git-23", ".gitignore を作る",
           "ログや一時ファイル、秘密情報などは、履歴に入れたくありません。リポジトリ直下の .gitignore というファイルに無視するパターンを1行ずつ書くと、"
           "git はそれらを未追跡一覧にも出さず、add からも守ります。\n"
           "拡張子で一括指定するには「*」（任意の文字列）を使います。",
           '現在のリポジトリの直下に .gitignore を作り、拡張子が .log の未追跡ファイルをすべて無視する設定を書きましょう。', 'echo "*.log" > .gitignore',
           ".gitignore ができ、*.log にあてはまるファイルは git から見えなくなります。.gitignore 自体は、履歴に入れて共有します。",
           accept=["echo '*.log' > .gitignore"], cwd="proj",
           git=G({"init": True}, {"write": {"app.log": "start\n", "debug.log": "debug\n", "main.py": "print('hi')\n"}}),
           goal=lambda t: t.path(".gitignore").is_file() and all(
               is_ignored(ignore_rules(scan(t, t.cwd)), n) for n in ("app.log", "debug.log")) and not is_ignored(ignore_rules(scan(t, t.cwd)), "main.py"),
           hints=["無視したいパターンを書いた、決まった名前のファイルを作ります。echo とリダイレクトで作れます。",
                  "ファイル名は .gitignore です。中身は、任意の文字列を表す記号と .log を並べた1行です。echo の出力を > でファイルに書き込みます。",
                  '入力例: echo "*.log" > .gitignore']),
    lesson("ex-git-24", "無視されているか確かめる",
           "「このファイルは .gitignore のどれかにあてはまるのか」を調べる道具が check-ignore サブコマンドです。"
           "無視されているファイル名だけが表示され、どれも無視されていなければ何も出ません。",
           '「app.log」が git に無視されているかを調べましょう。', "git check-ignore app.log",
           "app.log と表示されました。無視されている印です。",
           cwd="proj", git=G({"init": True}, {"write": {".gitignore": "*.log\n", "app.log": "start\n", "main.py": "x\n"}}),
           hints=["「無視されているか」を直接聞ける、専用のサブコマンドがあります。名前に ignore を含みます。",
                  'ls -a や git status で対象の名前と状態を確かめます。git の後ろに check-ignore と、調べたいファイル名を付けます。',
                  "入力例: git check-ignore app.log"]),
    lesson("ex-git-25", "無視したファイルを add すると",
           "無視しているファイルを名指しで add すると、git は「無視設定に載っているよ」と断ります（本当に必要なら -f で強制できます）。\n"
           "パスワード入りの設定ファイルを誤って載せないための安全装置です。実際に断られるところを見てみましょう。",
           '「app.log」を名指しでステージに載せようとして、断られることを確かめましょう。', "git add app.log",
           "The following paths are ignored と出て、追加されませんでした。誤って秘密を載せないための仕組みです。",
           expected_code=1, cwd="proj",
           git=G({"init": True}, {"write": {".gitignore": "*.log\n", "app.log": "start\n"}}),
           hints=["普通に add を試みるだけで、断られる様子が見られます。",
                  'ls -a や git status で対象の名前と状態を確かめます。git add の後ろに、無視されているファイル名を書きます。',
                  "入力例: git add app.log"]),
    lesson("ex-git-26", "ブランチの一覧を見る",
           "ブランチは、履歴の「枝」です。main から枝分かれして新機能を試し、うまくいったら main に取り込む、という使い方をします。\n"
           "branch サブコマンドをそのまま実行すると、ブランチの一覧が出ます。* が付いているのが、いま居るブランチです。",
           "ブランチの一覧を表示しましょう。", "git branch",
           "main に * が付いていて、いま居るブランチだと分かります。",
           accept=["git branch --list", "git branch -v"], cwd="proj", git=G(*HISTORY),
           hints=["履歴の「枝」を扱うサブコマンドの名前は、枝を意味する英単語です。",
                  "git の後ろに、branch と付けます。他の指定なしだと一覧になります。",
                  "入力例: git branch"]),
    lesson("ex-git-27", "ブランチを作る",
           "branch に新しい名前を渡すと、いまのコミットから新しいブランチが作られます。ただし、作っただけでは居る場所は変わりません。",
           "いまのコミットから、feature という名前のブランチを作りましょう（移動はしません）。", "git branch feature",
           "feature ができました。* はまだ main のままです。",
           cwd="proj", git=G(*HISTORY),
           goal=goal(lambda t, r: "feature" in r["branches"] and r["head"] == "main"),
           hints=["ブランチの一覧を出したときと同じサブコマンドに、新しい名前を渡します。",
                  "git branch の後ろに、作りたいブランチ名を書きます。",
                  "入力例: git branch feature"]),
    lesson("ex-git-28", "ブランチを移動する（switch）",
           "ブランチを切り替えるのは switch サブコマンドです。切り替えると、作業フォルダのファイルもそのブランチの状態に入れ替わります。\n"
           "古い資料では checkout という同じ働きのサブコマンドが使われています。どちらでも切り替えられます。",
           "feature ブランチに移動しましょう。", "git switch feature",
           "Switched to branch 'feature' と出ました。以降のコミットは feature に積まれます。",
           accept=["git checkout feature"], cwd="proj", git=G(*HISTORY, {"branch": "feature"}, {"switch": "main"}),
           goal=goal(lambda t, r: r["head"] == "feature"),
           hints=["ブランチを「切り替える」ことを意味する英単語のサブコマンドがあります。",
                  "git の後ろに switch と、移動先のブランチ名を書きます。",
                  "入力例: git switch feature"]),
    lesson("ex-git-29", "作って移動を1回で",
           "新しいブランチを作ってすぐ移動する場面はとても多いので、switch に -c（create）を付けると1回で済みます。"
           "古い書き方では、checkout に -b を付けます。",
           "feature-login という新しいブランチを作り、そのまま移動しましょう。", "git switch -c feature-login",
           "Switched to a new branch と出ました。",
           accept=["git checkout -b feature-login", "git switch --create feature-login"], cwd="proj", git=G(*HISTORY),
           goal=goal(lambda t, r: r["head"] == "feature-login" and "feature-login" in r["branches"]),
           hints=["「作る」と「移動する」を同時に行うオプションが、切り替えの道具にあります。",
                  "git switch に、作成（create）の頭文字のオプション -c と、新しい名前を付けます。",
                  "入力例: git switch -c feature-login"]),
    lesson("ex-git-30", "ブランチでコミットする",
           "ブランチ上でコミットすると、そのブランチだけが進みます。main には影響しません。これがブランチの価値です。\n"
           "いま feature ブランチに居て、login.html はステージ済みです。",
           "ステージ済みの内容を、メッセージ「Add login page」でコミットしましょう。", 'git commit -m "Add login page"',
           "feature だけが1つ進みました。main はまだ元のままです。",
           accept=["git commit -m 'Add login page'"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"branch": "feature"},
                 {"write": {"login.html": "<h1>login</h1>\n"}}, {"stage": ["login.html"]}),
           goal=goal(lambda t, r: r["head"] == "feature" and messages(r)[0] == "Add login page"
                     and r["branches"]["main"] != r["branches"]["feature"]),
           hints=["ここまでの流れと同じです。ステージ済みのものを履歴に確定します。",
                  'ls -a や git status で対象の名前と状態を確かめます。記録には git のコミット機能を使います。ステージ済みの内容を、課題で指定されたメッセージで記録します。',
                  '入力例: git commit -m "Add login page"']),
    lesson("ex-git-31", "main に戻ると変更が消える",
           "feature で作った login.html は、feature の履歴にしか入っていません。main に戻ると、作業フォルダからも消えます（履歴に残っているので、feature に戻せばまた現れます）。\n"
           "ブランチを切り替えると、フォルダの中身が入れ替わる様子を確かめましょう。",
           "main ブランチに戻りましょう。login.html が見えなくなるはずです。", "git switch main",
           "login.html が消えました。履歴の中に安全に残っています。",
           accept=["git checkout main"], cwd="proj", git=G(*FEATURE[:-1]),
           goal=lambda t: goal(lambda t, r: r["head"] == "main")(t) and not t.path("login.html").exists(),
           hints=["元のブランチに戻る操作です。さっきの切り替えと同じサブコマンドを使います。",
                  "git switch の後ろに、戻りたいブランチ名（最初から存在するほう）を書きます。",
                  "入力例: git switch main"]),
    lesson("ex-git-32", "ブランチを取り込む（merge）",
           "feature の作業が終わったら、main に取り込みます。取り込み先（main）に移動してから、取り込みたいブランチ名を渡して merge を実行します。\n"
           "main がその間に進んでいなければ、main の位置を feature まで動かすだけで済みます。これを fast-forward（早送り）と呼びます。",
           "いま main に居ます。feature ブランチの内容を取り込みましょう。", "git merge feature",
           "Fast-forward と出て、main が feature と同じ位置に進みました。",
           cwd="proj", git=G(*FEATURE),
           goal=goal(lambda t, r: r["branches"]["main"] == r["branches"]["feature"] and "login.html" in tree_of(r, r["branches"]["main"])),
           hints=["今いる場所に、別のブランチの変更を取り込む機能があります。「併合」を意味する英単語です。",
                  "git merge の後ろに、取り込みたいブランチの名前を書きます。",
                  "入力例: git merge feature"]),
    lesson("ex-git-33", "分かれた履歴は早送りできない",
           "main と feature の両方に別々のコミットがあると、位置を動かすだけでは取り込めません。本物の git は「マージコミット」を作りますが、"
           "この練習用の merge は早送りだけに対応していて、分かれた履歴は断ります。\n"
           "実際の現場では、先に main の変更を取り込む（rebase や merge）などで履歴をそろえます。",
           "feature の取り込みを試し、早送りできないと断られることを確かめましょう。", "git merge feature",
           "Not possible to fast-forward と出ました。履歴が分かれているときの目印です。",
           expected_code=128, cwd="proj", goal=refused_fast_forward("feature"),
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"branch": "feature"},
                 {"commit": "Add login page", "files": {"login.html": "<h1>login</h1>\n"}}, {"switch": "main"},
                 {"commit": "Update hello", "files": {"hello.txt": "Hello, Git!\nmain side\n"}}),
           hints=["普通に merge を試みるだけで、結果が確かめられます。",
                  "main に居る状態で、取り込みの道具に feature を渡します。",
                  "入力例: git merge feature"]),
    lesson("ex-git-34", "取り込み済みのブランチを消す",
           "取り込んだブランチは、役目を終えたら削除して整理します。-d は「取り込み済みなら消す」安全な削除で、"
           "未取り込みのものは断られます。履歴（コミット）自体は main に残るので、内容は失われません。",
           "取り込み済みの feature ブランチを削除しましょう。", "git branch -d feature",
           "Deleted branch feature と出ました。",
           accept=["git branch --delete feature"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"branch": "feature"}, {"switch": "main"}),
           goal=goal(lambda t, r: "feature" not in r["branches"]),
           hints=["ブランチの一覧と同じサブコマンドに、「削除」を意味するオプションを付けます。",
                  "git branch に、delete の頭文字のオプション -d と、消したいブランチ名を付けます。",
                  "入力例: git branch -d feature"]),
    lesson("ex-git-35", "ブランチ名を変更する",
           "古い git では、最初のブランチ名が master でした。いま居るブランチの名前を変えるには、branch に -m（move）と新しい名前を渡します。",
           "いま居るブランチ（master）の名前を main に変えましょう。", "git branch -m main",
           "名前が main に変わりました。",
           accept=["git branch -M main", "git branch -m master main", "git branch -M master main"], cwd="proj",
           git=G({"init": True, "branch": "master"}, {"commit": "Add hello", "files": BASE}),
           goal=goal(lambda t, r: r["head"] == "main" and "main" in r["branches"] and "master" not in r["branches"]),
           hints=["ブランチの名前を「付け替える」オプションがあります。移動（move）を意味する頭文字です。",
                  "git branch に -m と、新しい名前を付けます。今のブランチ名の指定は省略できます。",
                  "入力例: git branch -m main"]),
    lesson("ex-git-36", "変更を元に戻す（restore）",
           "ファイルを書き換えたが、やっぱりやめたい。そんなときは、最後にステージ（またはコミット）した状態に戻せます。"
           "restore サブコマンドにファイル名を渡します。\n"
           "注意：作業フォルダの未コミットの変更は、元に戻せなくなります。実行前に git diff で確認する習慣を付けましょう。",
           '「hello.txt」の作業中の変更を捨てて、コミット済みの状態に戻しましょう。', "git restore hello.txt",
           "hello.txt が元の内容に戻りました。",
           accept=["git checkout -- hello.txt", "git checkout hello.txt"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"write": {"hello.txt": "oops\n"}}),
           goal=lambda t: t.path("hello.txt").read_text(encoding="utf-8") == BASE["hello.txt"],
           hints=["作業フォルダの変更を、記録されている状態で「上書き」して戻したいのです。「復元」を意味する英単語のサブコマンドがあります。",
                  'ls -a や git status で対象の名前と状態を確かめます。git restore の後ろに、元に戻したいファイル名を書きます。',
                  "入力例: git restore hello.txt"]),
    lesson("ex-git-37", "ステージを取り消す",
           "間違って add してしまったときは、ステージだけを取り消せます（ファイルの内容は変わりません）。restore に、ステージ側を対象にするオプション --staged を付けます。\n"
           "status の表示にも、この使い方がヒントとして書かれています。",
           'ステージに追加した notes.txt を、ステージから外しましょう。作業中のファイル自体は残してください。', "git restore --staged notes.txt",
           "notes.txt が Changes to be committed から消え、未追跡に戻りました。中身は無事です。",
           accept=["git reset notes.txt", "git reset HEAD notes.txt"], cwd="proj",
           git=G({"init": True}, {"commit": "Add hello", "files": BASE}, {"write": {"notes.txt": "memo\n"}}, {"stage": ["notes.txt"]}),
           goal=goal(lambda t, r: "notes.txt" not in r["index"] and t.path("notes.txt").is_file()),
           hints=["元に戻す機能のうち、ステージだけを対象にする指定があります。",
                  'ls -a や git status で対象の名前と状態を確かめます。git restore に、「ステージ済み」を意味する長いオプション（staged）と、ファイル名を渡します。',
                  "入力例: git restore --staged notes.txt"]),
    lesson("ex-git-38", "コミットメッセージを直す",
           "メッセージを間違えたまま、まだ誰にも渡していないなら、直前のコミットを作り直せます。--amend は「修正」の意味です。"
           "-m で新しいメッセージを渡すと、直前のコミットがその文に置き換わります。\n"
           "共有済みの履歴を書き換えると他の人が困るので、自分だけのコミットに使いましょう。",
           "直前のコミットのメッセージを「Add hello.txt」に直しましょう（コミットの数は増やしません）。", 'git commit --amend -m "Add hello.txt"',
           "メッセージだけが直り、コミットの数は同じです。識別子は新しくなっています。",
           accept=["git commit --amend -m 'Add hello.txt'"], cwd="proj",
           git=G({"init": True}, {"commit": "Add helo", "files": BASE}),
           goal=goal(lambda t, r: messages(r) == ["Add hello.txt"]),
           hints=["コミットを「増やす」のではなく「直す」オプションがあります。修正を意味する英単語です。",
                  'ls -a や git status で対象の名前と状態を確かめます。記録には git のコミット機能を使います。新しい記録を増やす代わりに直前の記録を修正する指定と、メッセージの指定が必要です。',
                  '入力例: git commit --amend -m "Add hello.txt"']),
    lesson("ex-git-39", "直前のコミットを取り消す",
           "コミットを取り消したいときは reset を使います。--soft は「コミットだけ取り消し、変更はステージに残す」安全な方法です。"
           "HEAD~1 は「いまの1つ前」を意味します。\n"
           "--hard だと変更ごと消えるので、まずは --soft で十分です。",
           "直前のコミットを取り消し、その変更はステージに残しましょう。", "git reset --soft HEAD~1",
           "コミットが1つ減り、その内容はステージに戻りました。コミットし直せます。",
           accept=["git reset --soft HEAD^"], cwd="proj", git=G(*HISTORY),
           goal=goal(lambda t, r: len(history(r, head_id(r))) == 2 and "notes.txt" in r["index"]),
           hints=["履歴を巻き戻す道具があります。コミットだけ戻して変更を残すオプションを選びます。",
                  "git reset に --soft と、「1つ前」を表す指定を付けます。1つ前は HEAD の後ろにチルダと数字です。",
                  "入力例: git reset --soft HEAD~1"]),
    lesson("ex-git-40", "追跡をやめて削除する（rm）",
           "不要になったファイルは、git rm で「フォルダから削除」と「追跡の解除」を同時に行えます。通常の削除コマンドだと、削除した事実をさらに add する手間が要ります。",
           '追跡中の old.txt をGitの管理対象から外し、作業中のファイル自体も削除しましょう。keep.txt は残します。', "git rm old.txt",
           "rm 'old.txt' と出て、ファイルが消え、削除がステージされました。次のコミットで履歴に反映されます。",
           accept=["git rm -f old.txt"], cwd="proj",
           git=G({"init": True}, {"commit": "Add files", "files": {"old.txt": "old\n", "keep.txt": "keep\n"}}),
           goal=lambda t: not t.path("old.txt").exists() and goal(lambda t, r: "old.txt" not in r["index"] and "keep.txt" in r["index"])(t),
           hints=["削除と追跡の解除を一度に行う、git 専用のサブコマンドがあります。名前は通常の削除と同じです。",
                  'ls -a や git status で対象の名前と状態を確かめます。git rm の後ろに、削除したいファイル名を書きます。',
                  "入力例: git rm old.txt"]),
    lesson("ex-git-41", "名前を変える（mv）",
           "ファイルの名前変更も、git 経由なら「古い名前の削除」と「新しい名前の追加」をまとめてステージできます。",
           '追跡中の draft.txt の名前を final.txt に変更し、その変更をステージに反映しましょう。', "git mv draft.txt final.txt",
           "名前の変更がステージされました。内容が同じなら、git は履歴上も「名前の変更」として扱えます。",
           cwd="proj", git=G({"init": True}, {"commit": "Add draft", "files": {"draft.txt": "draft\n"}}),
           goal=lambda t: t.path("final.txt").is_file() and not t.path("draft.txt").exists() and goal(
               lambda t, r: "final.txt" in r["index"] and "draft.txt" not in r["index"])(t),
           hints=["git にも、移動・改名のためのサブコマンドがあります。通常の移動と同じ名前です。",
                  'ls -a や git status で対象の名前と状態を確かめます。git mv の後ろに、古い名前と新しい名前を順に並べます。',
                  "入力例: git mv draft.txt final.txt"]),
    lesson("ex-git-42", "リポジトリを複製する（clone）",
           "すでにあるリポジトリを丸ごと手元に複製するのが clone サブコマンドです。履歴・ブランチもすべて付いてきます。\n"
           "この練習用サーバーのリポジトリの URL は https://example.com/team/sample-repo.git です。複製すると、URL の最後の名前（.git を除く）のフォルダができます。"
           "（実際の通信はしない模擬です。）",
           'https://example.com/team/sample-repo.git を、現在のディレクトリ内に複製しましょう。複製先の名前は sample-repo にします。', f"git clone {URL}",
           "sample-repo フォルダができ、履歴ごと手に入りました。",
           cwd="proj", git=G(),
           goal=lambda t: "proj/sample-repo" in state(t)["repos"] and t.path("sample-repo/README.md").is_file(),
           hints=["既存のリポジトリを丸ごと手元に写す機能があります。複製を意味する英単語（クローン）です。",
                  "git clone の後ろに、複製元の URL を渡します。",
                  f"入力例: git clone {URL}"]),
    lesson("ex-git-43", "名前を指定して複製する",
           "clone の最後にフォルダ名を付けると、複製先のフォルダ名を自由に決められます。",
           "同じ URL（https://example.com/team/sample-repo.git）のリポジトリを、mycopy という名前のフォルダに複製しましょう。",
           f"git clone {URL} mycopy", "mycopy に複製されました。",
           cwd="proj", git=G(),
           goal=lambda t: "proj/mycopy" in state(t)["repos"] and "proj/sample-repo" not in state(t)["repos"],
           hints=["複製のとき、複製先の名前を追加で指定できます。",
                  "git clone の後ろに、URL、続けて新しいフォルダ名を並べます。",
                  f"入力例: git clone {URL} mycopy"]),
    lesson("ex-git-44", "複製元（origin）を確かめる",
           "clone したリポジトリには、複製元が origin という名前で登録されます。remote サブコマンドの -v（verbose）で、その URL が見られます。\n"
           "push や pull の相手は、この origin です。",
           "複製元の名前と URL を表示しましょう。", "git remote -v",
           "origin と URL が出ました。fetch は取得用、push は送信用の URL です。",
           cwd="proj/sample-repo", git=G({"clone": True}),
           hints=["リモート（遠隔）の登録情報を扱うサブコマンドがあります。",
                  "git remote に、詳細表示（verbose の頭文字）のオプションを付けます。",
                  "入力例: git remote -v"]),
    lesson("ex-git-45", "サーバー側のブランチも見る",
           "clone 直後、手元のブランチは main だけですが、サーバー側には他のブランチもあります。"
           "branch の -a（all）で、手元と、サーバー側の記録（remotes/origin/...）の両方が見えます。",
           "手元とサーバー側の両方のブランチを一覧表示しましょう。", "git branch -a",
           "remotes/origin/feature-docs が見えました。サーバーにだけあるブランチです。",
           accept=["git branch --all"], cwd="proj/sample-repo", git=G({"clone": True}),
           hints=["ブランチ一覧に、「すべて」を含めるオプションがあります。",
                  "git branch に、all の頭文字のオプションを付けます。",
                  "入力例: git branch -a"]),
    lesson("ex-git-46", "サーバー側のブランチで作業する",
           "サーバー側にだけあるブランチへ switch すると、同じ名前の手元ブランチが自動で作られ、サーバーのものを追跡する設定になります。",
           'origin にある feature-docs を追跡するローカルブランチ feature-docs を作り、そのブランチへ切り替えましょう。', "git switch feature-docs",
           "手元に feature-docs ができ、docs/guide.md が現れました。",
           accept=["git checkout feature-docs"], cwd="proj/sample-repo", git=G({"clone": True}),
           goal=lambda t: goal(lambda t, r: r["head"] == "feature-docs")(t) and t.path("docs/guide.md").is_file(),
           hints=["手元には無いが、サーバー側にあるブランチ名でも、切り替えの道具が面倒を見てくれます。",
                  "git switch の後ろに、サーバー側にあったブランチ名を書きます。",
                  "入力例: git switch feature-docs"]),
    lesson("ex-git-47", "サーバーより先に進んだか確かめる",
           "clone したあとにコミットを重ねると、手元がサーバーより先に進みます。status は、サーバーの記録と比べて「何コミット先行しているか」も教えてくれます。\n"
           "先行分は、push（この練習の範囲外）で送るまでサーバーに届いていません。",
           "状態を表示して、自分のコミットがサーバーより先に進んでいるか確かめましょう。", "git status",
           "Your branch is ahead of 'origin/main' by 1 commit と出ました。送信待ちのコミットがあるという意味です。",
           cwd="proj/sample-repo",
           git=G({"clone": True}, {"commit": "Update README", "files": {"README.md": "# sample-repo\n\n更新しました。\n"}}),
           hints=["「いまどうなっているか」を聞くサブコマンドです。",
                  "git の後ろに status と付けます。出力の2行目に注目します。",
                  "入力例: git status"]),
    lesson("ex-git-48", '現在のブランチを記録するファイルを探す',
           'Git の管理情報も、フォルダ内のファイルとして保存されています。管理情報を調べ、現在のブランチが書かれたファイルを探してみましょう。管理用のファイルは書き換えません。',
           'リポジトリの .git/HEAD を表示し、現在のブランチを示す情報を確認しましょう。', "cat .git/HEAD",
           "ref: refs/heads/main と読めました。HEAD は、いま居るブランチへの案内です。",
           cwd="proj", git=G(*HISTORY),
           hints=['管理情報には、通常の一覧に出ない項目もあります。現在のブランチを示す内容がないか調べましょう。',
                  'ls -a で管理用フォルダを見つけ、ls フォルダ名と cat で中を調べます。',
                  "入力例: cat .git/HEAD"]),
]


# The exercise names a repository at its starting directory. Working from a
# subdirectory (or inspecting the result from its parent) must not retarget it.
for _step in LESSONS:
    if _step.get("goal"):
        _step["goal"] = at_lesson_start(_step["goal"])
