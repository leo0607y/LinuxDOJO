# Copyright (c) 2026 leo0607y
"""未経験者向けの段階式教材。コマンドは engine.guided の模擬端末で練習する。

本物の bash や sudo / apt は実行しない。パスワード・外部通信も不要。
実践59問の登録とは独立しており、各モード内の位置で再開できる。
"""
from curriculum.advanced_lessons import ADVANCED
from curriculum.lesson_kit import (lesson_path, LS_VIEW, absent, all_of, content, cwd_is, editor, editor_closed,
                                   executable, has_package, is_dir, is_file, lesson)

_COMMON_WORDS = {"pwd", "ls", "cd", "cat", "echo", "hint", "lesson", "reset", "menu", "esc", "exit", "whoami", "hostname"}


def _is_sentence(line):
    """vim の入力モードで書いた「文」と見なせる行（コマンド名だけの入力は除く）。"""
    text = line.strip()
    return len(text) >= 4 and text.split()[0] not in _COMMON_WORDS


INTRO = [
    lesson("intro-01", "文字でコンピューターにお願いする",
           'Linux（リナックス）はコンピューターを動かす基本ソフトです。\nターミナルは、文字で操作をお願いする画面です。そのお願いを「コマンド」と呼びます。\nこのモードは練習用の模擬端末です。あなたのPCの設定やソフトは変更しません。\nまず半角の echo、半角スペース、こんにちはの順に入力し、Enterキーを押しましょう。\n画面の $ や「入力 >」は入力場所の目印（プロンプト）です。そこは写しません。\n困ったら hint で手がかりを見られます。最終的な入力例は answer で確認できます。reset でこの課題をやり直せます。\nmenu と入力して Enter で保存してメニューへ戻れます。間違えても減点はありません。',
           "「こんにちは」を画面に表示してみましょう。", "echo こんにちは",
           "表示できました！ echo は、後ろに書いた文字を表示するコマンドです。"),
    lesson("intro-02", "スペースと引用符を知る",
           "コマンド名と、その後ろの情報は半角スペースで区切ります。後ろの情報を「引数」と呼びます。\n"
           "英数字や記号は半角で入力します。大文字と小文字は別の文字です。\n"
           "文字の途中にスペースを含めたいときは、全体を半角の \" で囲めます。",
           '「hello Linux」という文字列を、空白も含めて1行で表示しましょう。', 'echo "hello Linux"',
           "hello Linux と表示されました。引用符は文字のまとまりを伝えるための記号です。"),
    lesson("intro-03", "今いる場所を調べる",
           "ファイルを入れる場所を「ディレクトリ」と呼びます。フォルダーと同じものです。\n"
           "ターミナルには、操作の基準になる「今いるディレクトリ」があります。\n"
           "pwd（ピーダブリューディー）は、その場所を表示します。",
           "現在地を表示しましょう。", "pwd",
           "出てきた / で区切られた住所を「パス」と呼びます。今は練習用の場所にいます。"),
    lesson("intro-04", "今あるものを一覧にする",
           "ls（エルエス）は、今いる場所のファイルやディレクトリの名前を一覧で表示します。\n"
           "小文字のエルと、小文字のエスです。数字の1ではありません。",
           '現在のディレクトリにあるファイルとディレクトリの名前を一覧表示しましょう。', "ls",
           "一覧を表示できました。welcome.txt などの名前が、ここにあるファイルです。"),
    lesson("intro-05", "ファイルの中を読む",
           "ファイルは文字や画像などを保存する入れ物です。\n"
           "cat（キャット）は、文字のファイルの中身を表示します。\n"
           "cat とファイル名の間には半角スペースを1つ入れます。",
           "今いるディレクトリの welcome.txt の内容を表示しましょう。", "cat welcome.txt",
           "読めました！ ls は「名前の一覧」、cat は「ファイルの中身」を表示します。"),
    lesson("intro-06", "コマンドに追加の指示をする",
           "コマンドの動きを変える追加の指示を「オプション」と呼びます。\n"
           "ls の -a は、ふだんは表示しないファイルも含めて表示する指示です。\n"
           "半角のマイナス - と、小文字の a を続けて書きます。",
           '現在のディレクトリを、名前が . で始まる隠し項目も含めて一覧表示しましょう。', "ls -a",
           "名前が . で始まるファイルも見えました。これを「隠しファイル」と呼びます。"),
    lesson("intro-07", "隠しファイルを読む",
           "隠しファイルも普通のファイルです。隠れているメモを見つけて、中身を読んでみましょう。",
           "今いるディレクトリの隠しファイル .memo の内容を表示しましょう。", "cat .memo",
           "見つけました！という文章が読めました。隠しファイルの中身も cat で読めます。"),
    lesson("intro-08", "入れ物を作る",
           "mkdir（メイクディレクトリ）は、新しいディレクトリを作ります。\n"
           "mkdir の後ろに、作りたい名前を指定します。",
           "practice という名前のディレクトリを作りましょう。", "mkdir practice",
           "作れました。何も表示されず入力場所に戻ることも、正常な結果です。"),
    lesson("intro-09", "操作した結果を確かめる",
           "コマンドの後に何も表示されなくても、失敗とは限りません。\n"
           "別のコマンドで結果を確かめる習慣をつけましょう。名前の一覧を見るコマンドを思い出してください。",
           "一覧を表示し、practice ディレクトリが作成されたことを確認しましょう。", "ls",
           "practice が一覧にあります。「作る→確かめる」ができました。"),
    lesson("intro-10", "別の場所へ移動する",
           "cd（シーディー）は、今いるディレクトリを変えるコマンドです。\n"
           "cd の後ろに、移動先のディレクトリ名を書きます。",
           "practice ディレクトリへ移動しましょう。", "cd practice",
           "practice に移動しました。次にファイルを作ると、この中に作られます。"),
    lesson("intro-11", "移動した場所を確かめる",
           "移動した後は、現在地が変わったことを確かめましょう。名前の一覧と住所の違いも意識しましょう。",
           "現在地を表示し、practice ディレクトリの中にいることを確認しましょう。", "pwd",
           "パスの最後に practice が付きました。cd の結果を pwd で確認できました。"),
    lesson("intro-12", "空のファイルを作る",
           "touch（タッチ）は、まだない名前なら空のファイルを作ります。\n"
           "すでにあるファイルに使うと、通常は中身を消さずに更新時刻を変えます。",
           '現在のディレクトリに note.txt というファイルを作りましょう。', "touch note.txt",
           "note.txt ができました。空のファイルなので、まだ中身の文章はありません。"),
    lesson("intro-13", "名前の一覧を自分で確認する",
           "作業用の場所に作ったファイルを確認しましょう。何も表示されなかった操作でも、結果を確かめることが大切です。",
           "今いるディレクトリにあるファイルとディレクトリの名前を一覧表示しましょう。", "ls",
           "note.txt が見つかりました。コマンドを組み合わせて、作成と確認ができました。"),
    lesson("intro-14", "ひとつ上へ戻る",
           "ディレクトリは入れ子になっています。今いる場所を入れている場所を「親ディレクトリ」と呼びます。\n"
           "..（半角ドット2つ）は、ひとつ上の親ディレクトリを表します。",
           "practice からひとつ上へ戻りましょう。", "cd ..",
           "戻れました。cd practice で中へ、cd .. でひとつ上へ移動できます。"),
    lesson("intro-15", "自分のユーザー名を知る",
           "Linuxは、誰が操作しているかを「ユーザー」で区別します。\n"
           "whoami（フーアムアイ）は、今の操作をしているユーザー名を表示します。\n"
           "この模擬端末では learner という練習用ユーザーです。",
           "自分のユーザー名を表示しましょう。", "whoami",
           "learner と表示されました。ここでの名前は練習用で、あなたのPCのユーザー名ではありません。"),
    lesson("intro-16", "sudo の意味を知る",
           "Linuxには、システム全体を変更できる管理者 root（ルート）がいます。\n"
           "sudo（スードゥー／スードー）をコマンドの前に付けると、許可された操作を管理者として実行できます。\n"
           "この模擬端末では本物の管理者権限は使いません。パスワードの入力も不要です。\n"
           "本物のLinuxでパスワードを聞かれた場合、入力しても画面に文字や * が出ないことがあります。",
           '管理者権限でコマンドを実行し、実行ユーザー名 root を表示しましょう。', "sudo whoami",
           "root と表示されました。sudo は必要な操作にだけ付けます。普段から何にでも付けるものではありません。"),
    lesson("intro-17", "インストールとは何か",
           "インストールとは、使いたいソフトをコンピューターに追加して使えるようにすることです。\n"
           "UbuntuやDebianという種類のLinuxでは、apt（エーピーティー）がソフトを管理します。\n"
           "--version は、そのコマンドの版（バージョン）を表示するオプションです。\n"
           "ここからの apt はすべて模擬操作です。通信や実際のインストールはしません。",
           "apt のバージョンを表示してみましょう。", "apt --version",
           "バージョンを確認できました。本物のLinuxでは、種類によって apt ではなく別の管理コマンドを使います。"),
    lesson("intro-18", "ソフトを探す",
           'ソフトを管理するときのまとまりを「パッケージ」と呼びます。\napt search 名前は、利用できるパッケージの一覧から探します。\nsearch は apt に「検索する」と伝える言葉です。このような操作名をサブコマンドと呼びます。\ntree（ツリー）は、ファイルやディレクトリのつながりを木の枝のように表示するソフトです。',
           "tree というパッケージを検索しましょう。", "apt search tree",
           "tree が見つかりました。検索だけならソフトは追加されません。"),
    lesson("intro-19", "追加する前に説明を読む",
           'apt show 名前は、そのパッケージの説明やバージョンを表示します。\n名前が似ているソフトもあるため、追加する前に説明を確かめましょう。',
           "tree の説明を読んでみましょう。", "apt show tree",
           "説明を表示できました。search は「探す」、show は「詳しい情報を見る」です。"),
    lesson("intro-20", "エラーは次の行動の手がかり",
           "apt の update は、入手できるソフトの情報一覧を更新する操作です。\n"
           "ソフト本体を新しくする操作とは別です。情報一覧の更新には通常、管理者権限が必要です。\n"
           "今回はあえて sudo なしで実行して、権限が足りないときの表示を見ます。\n"
           "エラーが出ることが、この練習の正解です。壊れたわけではありません。\n"
           "入力を間違えたら直して再入力できます。hint で手がかりを見られます。入力例は answer、開始状態への復元は reset です。",
           '管理者権限を使わずに、ソフトウェア情報の一覧を更新しようとしたときの権限不足エラーを確認しましょう。この課題では更新の成功を求めません。', "apt update",
           "権限不足の表示を確認できました。「Permission denied」などは、許可がないという手がかりです。",
           expected_code=100),
    lesson("intro-21", "必要な操作だけ管理者として実行する",
           "今回は管理者として、ソフトの情報一覧を更新します。先ほどの権限不足を踏まえ、必要な許可を付けて実行しましょう。",
           "管理者として、インストール可能なソフトの情報一覧を更新しましょう。", "sudo apt update",
           "情報一覧を更新できました。まだ tree 本体の追加はしていません。"),
    lesson("intro-22", "ソフトを追加する",
           'apt install 名前は、そのパッケージを追加します。\nここでコマンド名は apt、追加を指示するサブコマンドが install、追加対象の名前が tree です。\nシステムに変更を加えるので、通常は sudo が必要です。\n本物では容量や追加されるソフトを読み、確認に同意して進めます。知らないコマンドをそのまま実行しないことも大切です。\nここでは練習のため確認を簡略化しています。PCには何も追加されません。',
           '練習環境に tree パッケージをインストールしましょう。実際のPCには変更を加えません。', "sudo apt install tree",
           "模擬端末で tree が使えるようになりました。update は「情報更新」、install は「ソフト追加」です。"),
    lesson("intro-23", "追加したコマンドを使う",
           "追加したソフトは、そのコマンド名で使えるようになります。\n"
           "tree は、今いるディレクトリの中を枝分かれの図で表示します。",
           '追加したソフトを使い、現在のディレクトリとその中にある項目の階層を表示しましょう。', "tree",
           "practice と、その中の note.txt のつながりが見えます。追加したソフトを使えました。"),
    lesson("intro-24", "自分で思い出して使ってみる",
           "最後に復習です。「現在地を表示する」コマンドを使ってみましょう。\n"
           "全部を暗記する必要はありません。忘れたら説明や手本を見直して大丈夫です。\n"
           "ここまでの操作は模擬端末です。本物のLinuxへ移るときは、基礎練習を経て実践モードのStage 1へ進めます。\n"
           "本物ではコマンドが実際にファイルや設定へ作用します。sudo や削除は意味を確認してから使いましょう。",
           "今いるディレクトリのパスを表示しましょう。", "pwd",
           "はじめの一歩を終えました！次は基礎練習モードで、説明を思い出しながらファイル操作を練習できます。"),
]


BASIC = [
    lesson("basic-01", "操作の前に現在地を確かめる",
           "ここは基礎練習モード専用の模擬端末です。はじめてモードとは別に進み具合を保存します。\n"
           "コマンド名の意味を思い出しながら、自分で入力する練習をします。分からなければ手本を見て大丈夫です。\n"
           "分からなければ hint で手がかりを見られます。入力例は answer で確認できます。reset でこの課題を復元、menu で保存して戻れます。\n"
           "ファイル操作を始める前に、まず現在地を確かめましょう。",
           "現在地のパスを表示しましょう。", "pwd",
           "現在地を確認できました。これからこの練習用の場所にファイルを作ります。"),
    lesson("basic-02", "自分の作業場所を作る",
           "自分の作業用ディレクトリを用意しましょう。今回は課題を揃えるため、notes という名前を使います。",
           "notes というディレクトリを作りましょう。", "mkdir notes",
           "notes を作れました。何も表示されなくても正常に作成できています。"),
    lesson("basic-03", "作業場所へ移動する",
           "メモ用の作業ディレクトリに移動します。このあと作るファイルは、その中に置きます。",
           "notes ディレクトリへ移動しましょう。", "cd notes",
           "notes に移動できました。現在地を基準にファイルを操作することを覚えておきましょう。"),
    lesson("basic-04", "メモ用のファイルを作る",
           "空のファイルを作るコマンドを思い出しましょう。\n"
           ".txt は文字のファイルによく使う名前の末尾です。Linuxでは名前の一部として扱われます。",
           "memo.txt という空のファイルを作りましょう。", "touch memo.txt",
           "memo.txt を作れました。次はそこへ文章を保存します。"),
    lesson("basic-05", "表示した文字をファイルに保存する",
           "echo は通常、文字を画面に表示します。半角の > を使うと、その出力をファイルへ保存できます。\n"
           "これを「リダイレクト」と呼びます。> の後ろに保存先を書きます。\n"
           "すでに中身があるファイルへ > を使うと、前の内容は置き換わります。",
           'memo.txt に「Linuxの練習」を1行で保存しましょう。末尾には改行を付けます。', 'echo "Linuxの練習" > memo.txt',
           "ファイルに保存できました。画面に文字が出なかったのは、出力先がファイルになったためです。"),
    lesson("basic-06", "保存結果を確かめる",
           "保存した文章を読んで、意図した内容が残っているか確かめましょう。",
           "今いるディレクトリの memo.txt の内容を表示しましょう。", "cat memo.txt",
           'Linuxの練習と読めました。保存した結果を確認できました。'),
    lesson("basic-07", "文章を消さずに追加する",
           "> は内容を置き換えます。半角の >> を使うと、今の内容の後ろへ追加します。\n"
           "マイナスではなく、不等号の > を2つ続けて書きます。",
           'memo.txt の内容を残したまま、末尾に「毎日少しずつ」を新しい1行として追記しましょう。', 'echo "毎日少しずつ" >> memo.txt',
           "後ろへ追加できました。上書きする > と、追記する >> の違いが大切です。"),
    lesson("basic-08", "2行残っていることを確かめる",
           "追記したあとも、最初の文章が残っているかを確認しましょう。",
           'memo.txt の内容を表示し、元の行と追記した行の両方を確認しましょう。', "cat memo.txt",
           "2行表示されました。最初の文章を消さずに追加できました。"),
    lesson("basic-09", "コピーを作る",
           'cp（コピー）は、元のファイルを残して別のファイルを作ります。\n書く順番は `cp 元の名前 コピー先の名前` です。どちらが元かを確かめましょう。',
           "memo.txt を memo.bak にコピーしましょう。元の memo.txt は残してください。", "cp memo.txt memo.bak",
           "コピーできました。.bak はバックアップの目印としてよく使う名前です。"),
    lesson("basic-10", "元とコピーの両方を確認する",
           "コピーでは元のファイルも残ります。名前の一覧で2つあることを確かめましょう。\n"
           "結果を確かめるコマンドは、自分で思い出してみてください。",
           "今いるディレクトリの一覧を表示し、memo.txt と memo.bak の両方があることを確認しましょう。", "ls",
           "memo.txt と memo.bak が両方あります。コピーと移動の違いを次に学びます。"),
    lesson("basic-11", "ファイルの名前を変える",
           'mv（ムーブ）はファイルの移動に使います。同じ場所で別の名前を指定すると、名前の変更になります。\n書く順番は `mv 今の名前 新しい名前` です。cp と違い、元の名前は残りません。',
           'memo.bak の名前を archive.txt に変更しましょう。ファイルの内容は変えません。', "mv memo.bak archive.txt",
           "名前を変えられました。memo.bak だったファイルが archive.txt になっています。"),
    lesson("basic-12", "文章の中から必要な行を探す",
           'grep（グレップ）は、指定した文字を含む行だけを表示します。\ngrep、探す文字、ファイル名の順に、半角スペースで区切って書きます。ファイルの中身を書き換える操作ではありません。',
           "memo.txt から Linux を含む行を表示しましょう。大文字と小文字は区別します。", "grep Linux memo.txt",
           'Linuxの練習の行が見つかりました。大量の文章から必要な行を探すときにも使います。'),
    lesson("basic-13", "ファイルの行数を数える",
           "wc（ダブリューシー）は文字数などを数えるコマンドです。\n"
           "-l は行数を数えるオプションです。ここは小文字のエルで、数字の1ではありません。",
           "memo.txt の行数を表示しましょう。", "wc -l memo.txt",
           "2行と確認できました。echo で保存・追記した2行が数えられています。"),
    lesson("basic-14", "ファイルの詳しい情報を読む",
           "ls -l は、名前だけでなく、権限・大きさなどの詳しい情報を表示します。\n"
           "最初のほうにある rwx の並びは「誰が何をできるか」という権限です。\n"
           "r は読む、w は書き換える、x は実行する許可を表します。",
           "archive.txt の権限・所有者・サイズを含む詳しい一覧を表示しましょう。", "ls -l archive.txt",
           "詳しい情報を表示できました。権限は次の小さな練習でもう一度見ます。"),
    lesson("basic-15", "親ディレクトリへ戻る",
           "作業ディレクトリの中での作業をいったん終えます。ひとつ上のディレクトリへ戻りましょう。",
           "notes からひとつ上へ戻りましょう。", "cd ..",
           "戻れました。notes の中のファイルは、そのまま保存されています。"),
    lesson("basic-16", "実行する許可を追加する",
           "コマンドをまとめて書いたファイルを「スクリプト」と呼びます。練習用のものを用意しました。\n"
           "chmod（チェンジモード）は権限を変えます。u+x は「所有者に、実行する許可を追加」という意味です。\n"
           "この模擬端末では権限の変化を練習します。スクリプトは実行しません。",
           "script.sh の所有者に実行権限を追加しましょう。既存の読み取り・書き込み権限は残してください。", "chmod u+x script.sh",
           "実行する許可を追加できました。意味を確認して、必要な人に必要な権限だけを付けます。",
           files={"script.sh": "#!/bin/sh\necho Hello\n"}),
    lesson("basic-17", "権限の変更結果を確かめる",
           "権限を変えたら、結果を確かめます。所有者の権限の部分に x があれば、実行する許可が付いています。",
           'script.sh の所有者に実行権限 x が付いているか確認できる情報を表示しましょう。', "ls -l script.sh",
           "所有者の権限に x が付きました。変更→確認の流れができました。"),
    lesson("basic-18", "不要なコピーを削除する",
           'rm（リムーブ）は、指定したファイルを削除します。rm ファイル名の形で使います。削除したファイルは、本物のLinuxでは通常ゴミ箱に入りません。今回はメモのコピーだけを削除し、元のメモは残します。作業用の資料を読んで対象を確かめましょう。',
           "notes/archive.txt だけを削除しましょう。元の notes/memo.txt と notes ディレクトリは残してください。", "rm notes/archive.txt",
           "コピーを削除しました。本物のLinuxで削除するときも、対象のパスを先に確認しましょう。"),
    lesson("basic-19", "削除後も必要なファイルが残っているか見る",
           "削除した後も、必要なファイルが残っているか確かめます。メモ用の作業ディレクトリの一覧を表示しましょう。",
           "notes ディレクトリの中に残っているファイル名を一覧表示しましょう。", "ls notes",
           "memo.txt は残り、archive.txt はありません。必要なファイルを残して削除できました。"),
    lesson("basic-20", "パッケージを検索する復習",
           "ここからのソフト管理も模擬操作です。実際のインストール・削除や通信は行いません。まず追加したいソフトを検索しましょう。検索は情報を見るだけの操作です。",
           "tree というパッケージを検索しましょう。", "apt search tree",
           "パッケージを検索できました。次は詳しい情報を見ます。"),
    lesson("basic-21", "パッケージの説明を読む復習",
           "検索結果が目的に合っているか、追加する前にソフトの詳しい説明を読んで確かめましょう。",
           "tree の詳しい情報を表示しましょう。", "apt show tree",
           "説明を確認できました。追加する前に、何のソフトかを確認できています。"),
    lesson("basic-22", "必要なソフトを追加する復習",
           "情報一覧を更新する操作と、ソフト本体を追加する操作は別です。本物では表示された変更内容を読んでから同意します。この模擬端末では確認を簡略化しています。",
           "tree を追加しましょう。", "sudo apt install tree",
           "練習用の tree を追加できました。このモードの中だけで使えます。"),
    lesson("basic-23", "ディレクトリの構造を見直す",
           "追加したソフトを使って、ディレクトリとファイルのつながりを確認しましょう。元のメモが残っていることも見てみましょう。",
           "追加したソフトで、作業場所とその中にある項目の階層を表示しましょう。", "tree",
           "自分で作ったディレクトリとファイルのつながりを確認できました。"),
    lesson("basic-24", "ソフトを取り除く",
           'apt remove 名前は、指定したソフト本体を取り除く操作です。これを「アンインストール」と呼びます。本物のLinuxでは、取り除かれるソフトの一覧を確認してから同意します。今回は模擬操作なのでPCのソフトは変わりません。\nこのあとはコマンドの調べ方と、別のコンピューターの操作を学びます。',
           "練習用に追加した tree を取り除きましょう。", "sudo apt remove tree",
           "ソフト管理の基本を練習できました！次は調べ方と、安全なリモート操作へ進みましょう。"),
]

# 復習や途中のレッスンから始めても、必要なファイルと現在地を用意できるようにする。
# パスは各モードの模擬作業場所の中だけで解釈する。
for step in INTRO + BASIC:
    step.setdefault("cwd", ".")

INTRO[7].update(remove=["practice"])
INTRO[8].update(dirs=["practice"])
INTRO[9].update(dirs=["practice"])
INTRO[10].update(cwd="practice")
INTRO[11].update(cwd="practice", remove=["note.txt"])
INTRO[12].update(cwd="practice", files={"note.txt": ""})
INTRO[13].update(cwd="practice")
INTRO[21].update(apt_updated=True)
INTRO[22].update(packages=["tree"], dirs=["practice"], files={"practice/note.txt": ""})

_MEMO = "Linuxの練習\n"
_MEMO_TWO_LINES = _MEMO + "毎日少しずつ\n"
BASIC[1].update(remove=["notes"])
BASIC[2].update(dirs=["notes"])
for step in BASIC[3:15]:
    step["cwd"] = "notes"
BASIC[3].update(remove=["memo.txt"])
BASIC[4].update(files={"memo.txt": ""})
BASIC[5].update(files={"memo.txt": _MEMO})
BASIC[6].update(files={"memo.txt": _MEMO})
BASIC[7].update(files={"memo.txt": _MEMO_TWO_LINES})
BASIC[8].update(files={"memo.txt": _MEMO_TWO_LINES}, remove=["memo.bak"])
BASIC[9].update(files={"memo.txt": _MEMO_TWO_LINES, "memo.bak": _MEMO_TWO_LINES})
BASIC[10].update(files={"memo.txt": _MEMO_TWO_LINES, "memo.bak": _MEMO_TWO_LINES}, remove=["archive.txt"])
BASIC[11].update(files={"memo.txt": _MEMO_TWO_LINES})
BASIC[12].update(files={"memo.txt": _MEMO_TWO_LINES})
BASIC[13].update(files={"archive.txt": _MEMO_TWO_LINES})
BASIC[14].update(cwd="notes")
BASIC[16].update(files={"script.sh": "#!/bin/sh\necho Hello\n"}, modes={"script.sh": 0o744})
BASIC[17].update(files={"notes/memo.txt": _MEMO_TWO_LINES, "notes/archive.txt": _MEMO_TWO_LINES})
BASIC[18].update(files={"notes/memo.txt": _MEMO_TWO_LINES}, remove=["notes/archive.txt"])
BASIC[21].update(apt_updated=True)
BASIC[22].update(packages=["tree"], files={"notes/memo.txt": _MEMO_TWO_LINES})
BASIC[23].update(packages=["tree"])

# 調べ方と安全なリモート操作。以下も外部コマンド・実サーバーを使わない模擬課題。
# 指紋と鍵ファイルは明示的な教材用ダミーであり、実際の認証には利用できない。
_TRAINING_FINGERPRINT = "SHA256:TRAINING-NOT-A-REAL-FINGERPRINT"
_FINGERPRINT_NOTE = ("管理者から別の経路で受け取った、訓練サーバーの指紋\n"
                     "training-server: " + _TRAINING_FINGERPRINT + "\n"
                     "これは教材専用の架空の指紋です。実サーバーの値ではありません。\n")
# 実際の秘密鍵の形式を使わず、鍵指定とパーミッションだけを練習する。
_TRAINING_KEY = "DUMMY-NOT-A-REAL-KEY\n"
_REPORT = "INFO start\nINFO processing\nWARN retry\nINFO complete\n"

BASIC.extend([
    lesson("basic-25", "忘れたら使い方を調べる",
           "コマンドを全部暗記する必要はありません。使い方を自分で調べる方法を覚えましょう。\n"
           "多くのコマンドは --help を付けると、使えるオプションを表示します。\n"
           "半角のマイナスを2つ続け、help と書きます。この練習では短い説明を表示します。",
           "ls の使い方を表示しましょう。", "ls --help",
           "使い方を確認できました。知らないオプションは、まず説明を読んでから試せます。"),
    lesson("basic-26", "コマンドの説明書を読む",
           "man（マン）は、コマンドの説明書を表示する道具です。man の後ろに調べたい名前を書きます。\n"
           "本物の man は画面を切り替えて説明を表示します。矢印キーで移動し、q で元に戻れます。\n"
           "この模擬端末は短い説明をそのまま表示するため、q で閉じる操作は省略しています。",
           "ls の説明書を表示しましょう。", "man ls",
           "説明書を読めました。短い確認は --help、詳しい確認は man を使い分けられます。"),
    lesson("basic-27", "長いファイルは先頭から少し読む",
           "大きなログを cat で全部表示すると、必要な情報が流れてしまいます。\n"
           "head はファイルの先頭部分を表示します。-n の後ろに表示する行数を書きます。",
           "report.txt の先頭2行だけを表示しましょう。", "head -n 2 report.txt",
           "先頭2行だけ表示されました。少しだけ読みたいときの head を覚えました。",
           files={"report.txt": _REPORT}),
    lesson("basic-28", "ログの最後を少し読む",
           "tail はファイルの末尾を表示するコマンドです。ログの最後にある新しい出来事を読むときに使います。\n"
           "head と同じく、-n の後ろに行数を指定できます。\n"
           "本物の tail -f は追記を表示し続けます。その終了は Ctrl+C です。今回は行数の指定だけを練習します。",
           "report.txt の末尾2行だけを表示しましょう。", "tail -n 2 report.txt",
           "末尾2行だけ表示できました。head は先頭、tail は末尾です。",
           files={"report.txt": _REPORT}),
    lesson("basic-29", "名前が分かるファイルを探す",
           "ファイルの場所が分からないときは find を使います。\n"
           "find には、探し始める場所と、探す条件を続けて指定します。場所の . は今いる場所、-name はファイル名で探す指定です。\n"
           "その場所の下にあるフォルダの中も探します。この練習では完全に一致する名前を指定します。",
           "現在のディレクトリと、その下にあるディレクトリから note.txt を探しましょう。", "find . -name note.txt",
           "ファイルまでのパスが表示されました。ls は一覧、find は条件を指定して探す道具です。",
           files={"documents/note.txt": "検索練習のメモです。\n"}),
    lesson("basic-30", "前に入力したコマンドを振り返る",
           "history は、この端末で入力したコマンドの履歴を表示します。\n"
           "何を実行したかを振り返ると、同じ操作を再現したり、間違いを見つけたりできます。\n"
           "本物のシェルでは上矢印で前の入力を呼び出せます。ここでは履歴を見る操作を練習します。\n"
           "履歴に残るので、パスワードやAPIキーをコマンドへ直接書かないことも大切です。",
           "この模擬端末の入力履歴を表示しましょう。", "history",
           "履歴を確認できました。この表示は訓練用で、あなたのPCの本物の履歴は読みません。"),
    lesson("basic-31", "コマンドの成功と失敗を区別する",
           "コマンドは、画面の文字とは別に「終了コード」という数値で結果を知らせます。\n"
           "通常0は成功、0以外は失敗や条件不一致です。具体的な意味はコマンドによって違います。\n"
           "false は、何も表示せず終了コード1を返すコマンドです。今回は失敗の値を学ぶために使います。",
           "あえて失敗（終了コード1）を返すだけのコマンドを実行しましょう。", "false",
           "何も表示しなくても失敗を返すことがあります。次はその数値を確かめます。",
           expected_code=1, accept=["test 1 -eq 2"]),
    lesson("basic-32", "直前の終了コードを表示する",
           "$? は、直前のコマンドが返した終了コードを表す特別な記号です。\n"
           "echo に $? を渡すと、その数値を表示します。この課題では直前の終了コードを1にしてあります。\n"
           "本物のシェルでは、間に別のコマンドを実行すると、そのコマンドの終了コードに変わります。",
           "直前の終了コードを表示しましょう。", "echo $?",
           "1が表示されました。画面の文字だけでなく、終了コードでも実行結果を確認できます。",
           last_status=1),
    lesson("basic-33", "操作中のコンピューターを確認する",
           "これから別のコンピューターに接続するSSHを学びます。接続前に、自分がどちら側を操作しているか確かめます。\n"
           "hostname は、現在操作しているコンピューターの名前を表示するコマンドです。\n"
           "この模擬端末の手元側は dojo-local、接続先は training-server という架空の名前です。",
           "接続前のコンピューター名を確認しましょう。", "hostname",
           "dojo-local が手元側です。これからは現在地のパスだけでなく、コンピューター名も意識しましょう。"),
    lesson("basic-34", "SSHで接続先を指定する",
           'SSH（エスエスエイチ）は、別のコンピューターを暗号化された通信で操作する仕組みです。\nssh ユーザー名@接続先の順に指定します。learner@training-server は、接続先のlearnerとして入る指定です。\nこの課題は接続をシミュレートします。実通信もパスワード入力もありません。\n初めての接続では相手の指紋を確認します。今回は確認表示までを1つの練習として区切ります。',
           "ユーザー名 learner、接続先 training-server で、SSH接続を開始しましょう。", "ssh learner@training-server",
           "指紋の確認待ちになりました。まだ接続相手を確認していないので、次は接続を断る練習をします。",
           ssh_known=False),
    lesson("basic-35", "知らない相手を無条件に信用しない",
           "初回のSSH接続で表示される指紋（fingerprint）は、接続相手を見分けるための情報です。\n"
           "想定したサーバーの指紋か分からないまま yes と答えないでください。\n"
           "まず管理者などから別の経路で正しい指紋を入手して比べます。今回は確認前なので no と答えます。\n"
           "この練習の確認表示と指紋は架空のものです。実サーバーには接続しません。",
           "指紋をまだ確認できないので、接続を断りましょう。", "no",
           "接続を断れました。確認できない相手には接続しない判断も、大切な操作です。",
           ssh_pending=True, ssh_known=False, expected_code=255),
    lesson("basic-36", "管理者から受け取った指紋と比べる",
           "管理者から事前に別の経路で受け取った訓練サーバーの指紋を、ファイルに用意しました。接続時に表示される文字列と一致するか比べるため、まずその記録を読みましょう。\n"
           "指紋が急に変わった場合も、理由を確認するまで接続しません。警告を消すために記録を削除しないでください。",
           '手元に用意された server-fingerprint.txt を表示し、接続先のSSHホスト鍵の指紋を確認しましょう。', "cat server-fingerprint.txt",
           "次の接続では、この訓練用の指紋と同じ値が表示されることを確認します。",
           files={"server-fingerprint.txt": _FINGERPRINT_NOTE}),
    lesson("basic-37", "確認する準備ができてから接続する",
           "もう一度SSH接続を開始し、表示される指紋を事前の情報と比べます。\n"
           "訓練サーバーの期待する値は " + _TRAINING_FINGERPRINT + " です。\n"
           "ここでは説明を1操作ずつ進めるため、接続コマンドと確認への回答を別々の課題にしています。",
           "ポート22で、ユーザー名 learner、接続先 training-server へのSSH接続を開始しましょう。", "ssh learner@training-server",
           "確認待ちになりました。値が一致していることを読んでから、次の課題で接続を承認します。",
           ssh_known=False, accept=["ssh -p 22 learner@training-server"]),
    lesson("basic-38", "一致する指紋を確認して接続する",
           "表示された指紋が、管理者から別経路で受け取った値と一致する場合だけ yes と答えます。\n"
           "この訓練では、両方が " + _TRAINING_FINGERPRINT + " と一致しています。\n"
           "接続後に使うユーザー認証と、接続相手を確認する指紋の検証は別の手順です。\n"
           "実際には公開鍵認証やパスワード認証も必要です。この模擬端末では認証を簡略化しています。",
           "ポート22の training-server に learner として接続しようとしています。指紋が一致しているので、接続を承認しましょう。", "yes",
           "訓練サーバーに接続しました。これ以降の操作は手元側ではなく、接続先の中で行います。",
           ssh_pending=True, ssh_known=False),
    lesson("basic-39", "接続後は相手の名前を確認する",
           "SSH接続後は、同じ見た目のターミナルでも、接続先でコマンドを実行しています。手元側と区別するため、コンピューターの名前を確かめましょう。",
           "training-server（learner、SSH port 22）に接続中です。今操作しているコンピューター名を表示しましょう。", "hostname",
           "training-server が表示されました。今は接続先のコンピューターを操作しています。",
           remote=True, ssh_known=True),
    lesson("basic-40", "同じパスでも別のコンピューター",
           "手元側と同じパスが表示されても、接続先は別のコンピューターにある別の場所です。操作中のコンピューターと現在地の両方を意識しましょう。",
           "training-server（learner、SSH port 22）での現在地を表示しましょう。", "pwd",
           "接続先の /home/learner を確認できました。同じ名前のパスでも、ファイルが共有されるわけではありません。",
           remote=True, ssh_known=True),
    lesson("basic-41", "接続先のファイルを読む",
           "接続先にサーバー側のメモを用意しました。手元側のファイルとは別のものです。実際の接続先で削除や設定変更をするときも、操作する相手と場所を先に確かめましょう。",
           'training-server に learner としてSSH接続中です。接続先の server-note.txt の内容を表示しましょう。', "cat server-note.txt",
           "接続先にあるメモを読めました。SSHで入った後も、基本のファイル操作を使います。",
           remote=True, ssh_known=True, files={"server-note.txt": "訓練サーバー側のメモです。\n"}),
    lesson("basic-42", "接続を終えて手元側へ戻る",
           "SSH接続を終えるときは、接続先で exit と入力します。\n"
           "接続が閉じ、手元側のターミナルへ戻ります。ターミナル画面全体が必ず閉じるわけではありません。\n"
           "この模擬端末でも、接続先の exit はメニューへ戻る操作と区別します。",
           "training-server（learner、SSH port 22）でのSSH接続を終了しましょう。", "exit",
           "手元側の dojo-local に戻りました。接続先で作業し、exit で戻る流れを練習できました。",
           remote=True, ssh_known=True),
    lesson("basic-43", "ポートと秘密鍵を指定する",
           "SSHは通常22番ポートへ接続します。管理者から別の番号を指定された場合は -p の後ろに番号を書きます。\n"
           "-i の後ろには、自分が使う秘密鍵ファイルのパスを書きます。今回は2222番を使う設定の練習です。\n"
           "公開鍵は接続先への登録用、秘密鍵は自分の手元で守るものです。秘密鍵を相手やチャットへ渡しません。\n"
           "ここで使う鍵は無効な教材用ダミーで、実際の秘密鍵は作成も使用もしません。",
           'ポート2222・鍵 .ssh/training_key・ユーザー名 learner を指定し、training-server にSSH接続しましょう。',
           "ssh -p 2222 -i .ssh/training_key learner@training-server",
           "指定した接続方法で入りました。-p は接続先のポート、-i は自分の秘密鍵の指定です。",
           ssh_known=True, files={".ssh/training_key": _TRAINING_KEY}, modes={".ssh/training_key": 0o600}),
    lesson("basic-44", "接続方法が違っても終了は同じ",
           "鍵やポートを指定して接続した場合も、作業が終われば接続を閉じます。接続したまま手元側のつもりで操作しないよう、表示を意識しましょう。",
           "training-server（learner、SSH port 2222）でのSSH接続を終了して手元側へ戻りましょう。", "exit",
           "戻れました。次はSSHの仕組みを使って、ファイルをコピーする練習です。",
           remote=True, ssh_known=True),
    lesson("basic-45", "手元のファイルを接続先へコピーする",
           'scp（エスシーピー）は、SSHでファイルをコピーするコマンドです。元、先の順に指定します。\nユーザー名@接続先:パスと書いた側がリモートです。コロン : も含めて入力します。\n手元のメモを相手側へ別の名前で送るときも、元（手元）を先、先（リモート）を後に書きます。\nscp はコピー後も手元側にいます。実際の通信やファイル転送はせず、教材内で再現します。',
           '手元の note.txt を、training-server の learner のホームディレクトリへ upload.txt という名前でコピーしましょう。SSHのポートは22です。',
           "scp -P 22 note.txt learner@training-server:upload.txt",
           "手元側から接続先へのコピーを練習できました。元と先のどちらがリモートかを読むことが大切です。",
           ssh_known=True, files={"note.txt": "手元側から送る練習用メモです。\n"}),
    lesson("basic-46", "接続先のファイルを手元へコピーする",
           "今度は接続先のファイルを手元へ受け取ります。転送の向きと、どちらがコピー元・コピー先かを考えましょう。SSHの接続先は training-server、ユーザーは learner、ポートは22です。\n"
           "ポート指定が必要な場合、ssh は小文字 -p、scp は大文字 -P を使う違いもあります。",
           'training-server の learner のホームディレクトリにある download.txt を、手元の received.txt にコピーしましょう。SSHのポートは22です。',
           "scp -P 22 learner@training-server:download.txt received.txt",
           "接続先から手元側へのコピーを練習できました。転送の向きを確認してから実行しましょう。",
           ssh_known=True, remote_files={"download.txt": "接続先から受け取る練習用メモです。\n"}, remove=["received.txt"]),
    lesson("basic-47", "認証エラーを読んで原因を分ける",
           "SSHで Permission denied と出た場合は、ユーザー名や鍵、接続先での登録・許可を確認します。\n"
           "接続先へのネットワークが不通なこととは別の種類のエラーです。\n"
           "今回は許可されていないguestで接続し、認証エラーを読むことが正解です。\n"
           "解決のために秘密鍵を公開したり、確認できない設定をそのまま変更したりしません。",
           "ポート22、ユーザー名 guest、接続先 training-server で接続を試して、認証エラーを読みましょう。", "ssh -p 22 guest@training-server",
           "認証が拒否されました。まずユーザー名・使用する鍵・接続先の許可を確認する場面だと分かりました。",
           ssh_known=True, expected_code=255, accept=["ssh guest@training-server"]),
    lesson("basic-48", "接続できないエラーを切り分ける",
           "Connection refused は、その宛先・ポートで接続を受け付けるサービスがない場合などの表示です。\n"
           "今回はSSHが動いていない9999番をあえて指定して、表示を読みます。認証エラーとは区別しましょう。\n"
           "本物では接続先名と指定ポート、サーバーのSSHサービスやファイアウォール設定を管理者と確認します。\n"
           "ここまでで調べ方とSSHの基本を練習しました。次は、サーバーでファイルを書き換えるときに使う vim を学びます。",
           "ポート 9999、ユーザー名 learner、接続先 training-server で接続を試し、接続拒否の表示を読みましょう。", "ssh -p 9999 learner@training-server",
           "認証の問題と接続先・ポートの問題を分けて考えられました。忘れたら説明や手本を見直して大丈夫です。",
           ssh_known=True, expected_code=255),
])

# ---- vim: インストールから、書く・保存する・やめる・直すまで
_TODO = ["買い物", "不要な行", "掃除"]
_APP_LOG = ["INFO 起動しました", "INFO 設定を読み込みました", "ERROR 接続できません", "INFO 再試行します"]
_ESC_NOTE = ("本物の vim では Esc キーを押します。この練習では esc と入力して Enter でも同じ扱いです"
             "（Windows のコンソールでは Esc キーが入力を消してしまうため）。")
_DRAFT = "元の下書き\n"

BASIC.extend([
    lesson("basic-49", "ターミナルでファイルを書く道具",
           "サーバーの設定ファイルを直すときは、ターミナルの中で動く「テキストエディタ」を使います。\n"
           "代表的なものが vim（ヴィム）です。ただし、最初から入っていない環境もあります。\n"
           "まず vim というエディタでファイルを開こうとして、何が表示されるか読んでみましょう。エラーも次の行動の手がかりです。",
           'vim が未導入の練習環境で memo.txt を開こうとし、コマンドが見つからないことを確認しましょう。', "vim memo.txt",
           "Command 'vim' not found と表示されました。入っていないので、自分でインストールします。",
           expected_code=127, packages=[], apt_updated=False, accept=["vi memo.txt"]),
    lesson("basic-50", "インストールの前に一覧を更新する",
           "先ほどのエラーから、必要なエディタが入っていないと分かりました。インストールする前に、取得できるソフトの情報一覧を最新にしましょう。",
           '管理者権限で、インストール可能なソフトの情報一覧を更新しましょう。', "sudo apt update",
           "一覧を更新できました。次は vim がどんなソフトか確かめます。",
           packages=[], apt_updated=False, goal=lambda t: t.progress["apt_updated"]),
    lesson("basic-51", "入れるソフトを確かめる",
           "知らない名前のソフトをいきなり入れず、説明を読んでから入れる習慣をつけましょう。",
           "vim の説明を表示しましょう。", "apt show vim",
           "テキストエディタだと確認できました。",
           packages=[], apt_updated=True, accept=["apt search vim"]),
    lesson("basic-52", "vim をインストールする",
           "確認できたので vim を追加します。本物の Ubuntu では -y を付けると確認の質問に自動で yes と答えます。\n"
           "付けても付けなくても構いません。中身を読んでから同意する習慣があるなら、付けないほうが安全です。",
           "vim をインストールしましょう。", "sudo apt install vim",
           "vim が使えるようになりました（模擬）。",
           packages=[], apt_updated=True, goal=has_package("vim"), accept=["sudo apt install -y vim"]),
    lesson("basic-53", "入ったかどうか確かめる",
           "インストールしたら、本当に使えるか確かめます。確かめ方は1つではありません。\n"
           "--version を付けるとバージョンを表示します。which はコマンドの置き場所を表示します。",
           "vim が使えることを確認しましょう。", "vim --version",
           "使える状態になっていました。インストールの後は確認、が基本です。",
           packages=["vim"], accept=["which vim", "vi --version"]),
    lesson("basic-54", "vim でファイルを開く",
           "vim の後ろにファイル名を書くと開きます。まだないファイル名なら、新しいファイルとして開きます。\n"
           "開いた直後は「ノーマルモード」です。キーを押すと文字ではなく、移動や削除などの命令になります。\n"
           "画面の下に [NORMAL] や -- INSERT -- と今のモードが出るので、いつも確かめましょう。",
           "vim で memo.txt を開きましょう。", "vim memo.txt",
           "開けました。行の左の > は今いる行（カーソル）の印です。",
           packages=["vim"], remove=["memo.txt"], accept=["vi memo.txt"],
           goal=editor(lambda e: e["key"] == "memo.txt")),
    lesson("basic-55", "文字を書けるモードにする",
           "文字を書くには「入力モード」に切り替えます。i（insert の i）を入力します。\n"
           "a や o でも入力モードになります（a はカーソルの後ろ、o は下に新しい行を作って入力）。\n"
           "この練習では 1回の Enter までを1つの操作として扱います。",
           "入力モードに切り替えましょう。", "i",
           "画面の下が -- INSERT -- になりました。ここからは打った文字がそのまま書かれます。",
           packages=["vim"], accept=["a", "o"],
           editor={"file": "memo.txt", "lines": [], "continue": True}, goal=editor(lambda e: e["mode"] == "insert")),
    lesson("basic-56", "好きな文を書く",
           "入力モードでは、打った文字がファイルに書かれます。この練習では Enter で1行ずつ書きます。\n"
           "書く内容は自由です。学んだことや目標など、短い文を考えてみましょう。\n"
           "（hint・lesson・reset・menu は練習の操作として扱うので、それ以外の文にしましょう）",
           "memo.txt に、4文字以上の文章を1行書きましょう。Vimの操作だけを表す記号やコマンドではなく、文章を入力してください。", "毎日少しずつLinuxを学ぶ",
           "書けました！ [+] は「まだ保存していない変更がある」という印です。",
           packages=["vim"], editor={"file": "memo.txt", "lines": [], "mode": "insert", "continue": True},
           goal=editor(lambda e: any(_is_sentence(x) for x in e["lines"]))),
    lesson("basic-57", "命令を出すモードへ戻る",
           "保存や終了は、ノーマルモードに戻ってから命令します。\n" + _ESC_NOTE + "\n"
           "vim で困ったら、まず Esc でノーマルモードへ戻る、と覚えておきましょう。",
           "ノーマルモードに戻りましょう。", "esc",
           "[NORMAL] に戻りました。ここから保存や終了の命令を出せます。",
           packages=["vim"], editor={"file": "memo.txt", "lines": ["毎日少しずつLinuxを学ぶ"],
                                     "mode": "insert", "modified": True, "continue": True},
           goal=editor(lambda e: e["mode"] == "normal")),
    lesson("basic-58", "保存して終了する",
           ": （コロン）で始まる入力は、保存や終了などの命令です。\n"
           ":w は保存（write）、:q は終了（quit）。2つを合わせた :wq で保存して終了します。\n"
           ":x や ZZ（大文字のZを2回）でも、保存して終了できます。",
           "保存して vim を終了しましょう。", ":wq",
           "保存してターミナルに戻りました。vim の「やめ方」は最初の大きな関門です。もう突破しました！",
           packages=["vim"], accept=[":x", "ZZ"],
           editor={"file": "memo.txt", "lines": ["毎日少しずつLinuxを学ぶ"], "modified": True, "continue": True},
           goal=all_of(editor_closed, is_file("memo.txt"), lambda t: lesson_path(t, "memo.txt").read_text(encoding="utf-8").strip() != "")),
    lesson("basic-59", "保存した内容を確かめる",
           "vim を閉じた後は、いつものコマンドで内容を確かめられます。中身を表示するコマンドを思い出しましょう。",
           "今いるディレクトリの memo.txt の内容を表示しましょう。", "cat memo.txt",
           "自分で書いた文が保存されていました。",
           initial_files={"memo.txt": "毎日少しずつLinuxを学ぶ\n"}),
    lesson("basic-60", "保存しないでやめようとすると",
           "間違えて書き換えてしまい、保存せずにやめたい場面もあります。\n"
           "変更があるのに普通に終了（quit）しようとすると、vim は止めてくれます。表示されるメッセージを読んでみましょう。",
           '変更が未保存のまま、vim に通常の終了を指示しましょう。終了せず、保存が必要だと表示されることを確認します。', ":q",
           "E37 は「保存していない変更がある」という警告です。vim が変更を守ってくれました。",
           packages=["vim"], files={"draft.txt": _DRAFT}, expected_code=1,
           editor={"file": "draft.txt", "lines": ["元の下書き", "間違えて書いた行"], "modified": True}),
    lesson("basic-61", "変更を捨てて終了する",
           "メッセージにあった ! は「分かったうえで強制する」という意味です。\n"
           ":q! と入力すると、変更を保存せずに終了します。ファイルは開く前の内容のままです。",
           "変更を保存せずに終了しましょう。", ":q!",
           "保存せずに終了できました。draft.txt は元の内容のままです。",
           packages=["vim"], files={"draft.txt": _DRAFT},
           editor={"file": "draft.txt", "lines": ["元の下書き", "間違えて書いた行"], "modified": True},
           goal=all_of(editor_closed, content("draft.txt", _DRAFT))),
    lesson("basic-62", "1行まるごと消す",
           "ノーマルモードで dd と入力すると、カーソルのある行を削除します。\n"
           "カーソル（>）は2行目の「不要な行」にあります。j で下、k で上へ動かすこともできます。",
           "「不要な行」を削除しましょう。", "dd",
           "1行消えました。削除した行は覚えられていて、p で貼り付けることもできます。",
           packages=["vim"], files={"todo.txt": "\n".join(_TODO) + "\n"},
           editor={"file": "todo.txt", "lines": list(_TODO), "cursor": 1},
           goal=editor(lambda e: e["lines"] == ["買い物", "掃除"])),
    lesson("basic-63", "間違えたら取り消す",
           "u（undo の u）は、直前の変更を取り消します。消しすぎたときも慌てなくて大丈夫です。\n"
           "今の画面は「不要な行」を消した直後です。取り消して元に戻してみましょう。",
           "直前の削除を取り消しましょう。", "u",
           "元に戻りました。vim では「Esc → u」で、たいていの失敗から戻れます。",
           packages=["vim"], files={"todo.txt": "\n".join(_TODO) + "\n"},
           editor={"file": "todo.txt", "lines": ["買い物", "掃除"], "cursor": 1, "modified": True,
                   "undo": list(_TODO)},
           goal=editor(lambda e: e["lines"] == _TODO)),
    lesson("basic-64", "文字を探して移動する",
           "長いファイルでは、目で探すより検索が速いです。ノーマルモードで / の後ろに探す文字を書きます。\n"
           "見つかった行へカーソルが移動します。ログからエラーを探すときによく使います。",
           "app.log の中で ERROR を探しましょう。", "/ERROR",
           "ERROR の行へ移動しました。",
           packages=["vim"], files={"app.log": "\n".join(_APP_LOG) + "\n"},
           editor={"file": "app.log", "lines": list(_APP_LOG)},
           goal=editor(lambda e: "ERROR" in e["lines"][e["cursor"]])),
    lesson("basic-65", "上書き保存だけする",
           "長い作業の途中では、終了せずにこまめに保存します。今は2行目に「今日の目標」を書いた後の状態です。",
           "vim を開いたまま保存しましょう。", ":w",
           "保存できました。[+] の印が消えたら、保存済みです。",
           packages=["vim"], files={"plan.txt": "勉強の計画\n"},
           editor={"file": "plan.txt", "lines": ["勉強の計画", "今日の目標: vim を使う"], "modified": True},
           goal=all_of(editor(lambda e: not e["modified"]),
                       content("plan.txt", "勉強の計画\n今日の目標: vim を使う\n"))),
    lesson("basic-66", "保存済みならそのまま閉じる",
           "保存した後なら、変更を失わずに閉じられます。ここまでで vim の「開く・書く・戻る・保存・やめる・直す・探す」をひと通り練習しました。\n"
           "実際のサーバーでは、設定ファイルを直す前にコピーを取っておくとさらに安心です。",
           "vim を終了しましょう。", ":q",
           "vim の基本を練習できました！ 毎日少しずつ使うと、手が覚えてきます。",
           packages=["vim"], accept=[":wq", ":x", "ZZ", ":q!"], files={"plan.txt": "勉強の計画\n今日の目標: vim を使う\n"},
           editor={"file": "plan.txt", "lines": ["勉強の計画", "今日の目標: vim を使う"]},
           goal=all_of(editor_closed, content("plan.txt", "勉強の計画\n今日の目標: vim を使う\n"))),
])

# 追加課題も一覧から単独で選び、同じ初期条件で復習できる。
for step in BASIC[24:]:
    step.setdefault("cwd", ".")
    step.setdefault("remote", False)
    step.setdefault("ssh_known", False)
    step.setdefault("ssh_pending", False)

for step in INTRO + BASIC[:24]:
    step.setdefault("remote", False)
    step.setdefault("ssh_pending", False)

# ---- 正解は1つではない。同じ目的に届く書き方も受け付ける。
INTRO[1].update(accept=["echo 'hello Linux'"])
INTRO[5].update(accept=["ls -la", "ls -al", "ls -a ."])
INTRO[7].update(goal=is_dir("practice"), accept=["mkdir -p practice"])
INTRO[8].update(accept=LS_VIEW)
INTRO[9].update(goal=cwd_is("practice"), accept=["cd ./practice", "cd /home/learner/practice"])
INTRO[11].update(goal=is_file("note.txt"))
INTRO[12].update(accept=LS_VIEW)
INTRO[13].update(goal=cwd_is("."), accept=["cd /home/learner", "cd"])
INTRO[21].update(packages=[], goal=has_package("tree"), accept=["sudo apt install -y tree"])
BASIC[1].update(goal=is_dir("notes"), accept=["mkdir -p notes"])
BASIC[2].update(goal=cwd_is("notes"), accept=["cd ./notes", "cd /home/learner/notes"])
BASIC[3].update(goal=content("memo.txt", ""))
BASIC[4].update(goal=content("memo.txt", _MEMO), accept=["echo Linuxの練習 > memo.txt", "echo 'Linuxの練習' > memo.txt"])
BASIC[6].update(goal=content("memo.txt", _MEMO_TWO_LINES), accept=["echo 毎日少しずつ >> memo.txt"])
BASIC[8].update(goal=all_of(content("memo.bak", _MEMO_TWO_LINES), content("memo.txt", _MEMO_TWO_LINES)))
BASIC[9].update(accept=LS_VIEW)
BASIC[10].update(goal=all_of(content("archive.txt", _MEMO_TWO_LINES), absent("memo.bak")))
BASIC[14].update(goal=cwd_is("."), accept=["cd /home/learner", "cd"])
BASIC[15].update(goal=lambda t: t.mode_of(lesson_path(t, "script.sh")) & 0o744 == 0o744, accept=["chmod +x script.sh", "chmod 755 script.sh"])
BASIC[17].update(
    files={"notes/memo.txt": _MEMO_TWO_LINES, "notes/archive.txt": _MEMO_TWO_LINES},
    initial_files={"notes/guide.txt": "notes/memo.txt は元のメモ、notes/archive.txt はそのコピーです。\n"},
    goal=lambda t: (absent("/home/learner/notes/archive.txt")(t)
                    and is_file("/home/learner/notes/memo.txt")(t)),
    accept=["rm ./notes/archive.txt"])
BASIC[21].update(packages=[], goal=has_package("tree"), accept=["sudo apt install -y tree"])
BASIC[23].update(goal=lambda t: "tree" not in t.progress["packages"], accept=["sudo apt remove -y tree"])

# ---- ヒントは必要な段階数で、考え方から道具へ進む。完成した入力例は answer で表示する。
_HINTS = {
    "intro-01": ("画面に文字を表示してもらいたい、という場面です。表示する文字を、お願いの後ろに添えます。",
                 "文字を表示するコマンドは echo です。後ろに半角スペースを空けて、表示したい言葉を書きます。"),
    "intro-02": ("スペースを含む文字を、ひとまとまりとして表示したい場面です。まとまりを記号で囲みます。",
                 "表示するコマンドは echo です。囲む記号は半角の \" です。"),
    "intro-03": ("今いる場所の住所（パス）を知りたい場面です。住所を表示する短い名前のコマンドがありました。",
                 "ピーダブリューディーと読む、3文字のコマンドです。"),
    "intro-04": ("ここに何があるかを、名前の一覧で見たい場面です。",
                 "英語の list（一覧にする）の頭2文字で、小文字の l で始まります。"),
    "intro-05": ("ファイルの中の文章を画面に出したい場面です。中身を表示する道具と、ファイル名が必要です。",
                 "ls で歓迎のメッセージが入ったファイルを探し、cat の後ろに見つけた名前を書きます。"),
    "intro-06": ("ふだんは見えないファイルも含めて一覧にしたい場面です。一覧を出す道具に追加の指示を付けます。",
                 "道具は ls です。「すべて」を表す小文字の a を、マイナス記号 - の後ろに付けます。"),
    "intro-07": ("ふだんの一覧に見えないメモも探してみましょう。見つけたら中身を読む、という順で進めます。",
                 "ls -a で隠しファイルも一覧に出します。メモを見つけたら、cat に名前の最初の . も含めて渡します。"),
    "intro-08": ("新しい入れ物（ディレクトリ）を作りたい場面です。作る道具と、作りたい名前が必要です。",
                 "道具は mkdir です。後ろに半角スペースを空けて、作りたい名前を書きます。"),
    "intro-09": ("何も表示されなかった操作の結果を、名前の一覧で確かめたい場面です。",
                 "英語の list（一覧にする）の頭2文字で、小文字の l で始まります。"),
    "intro-10": ("今いる場所を、別のディレクトリへ変えたい場面です。移動する道具と、移動先の名前が必要です。",
                 "まず ls で作業用ディレクトリの名前を確かめ、cd の後ろにその名前を書きます。"),
    "intro-11": ("移動後の住所を表示して、今いる場所を確かめたい場面です。",
                 "print working directory（作業中の場所を表示する）の頭文字を並べた、小文字3文字のコマンドです。"),
    "intro-12": ("中身が空のファイルを新しく作りたい場面です。ファイルを作る（時刻を更新する）道具を使います。",
                 "道具は touch です。後ろに半角スペースを空けて、作りたいファイル名を書きます。"),
    "intro-13": ("作ったものが今いる場所にあるか、名前の一覧で確かめたい場面です。",
                 "英語の list（一覧にする）の頭2文字で、小文字の l で始まります。"),
    "intro-14": ("今いる場所を入れている、ひとつ上のディレクトリへ戻りたい場面です。移動の道具と、上を表す記号を使います。",
                 "change directory（場所を変える）の頭文字を並べた、小文字2文字のコマンドです。ひとつ上を表す記号は、半角のドット2つです。"),
    "intro-15": ("今の操作をしているのが誰かを知りたい場面です。「私は誰」を意味する名前のコマンドがあります。",
                 "who am i（私は誰）をつなげた名前の、小文字6文字のコマンドです。引数は要りません。"),
    "intro-16": ("管理者として何かを実行する練習です。実行したいコマンドの前に、管理者の許可を借りる言葉を付けます。",
                 "前に付ける言葉は sudo です。その後ろに whoami を続けます。"),
    "intro-17": ("ソフトを管理する道具の版（バージョン）を知りたい場面です。版を表示するオプションを付けます。",
                 "道具は apt です。バージョンを表示するオプションは、マイナス2つの --version です。"),
    "intro-18": ("利用できるソフトの一覧から、名前で探したい場面です。ソフト管理の道具に「探す」を伝えます。",
                 "道具は apt、探すという意味のサブコマンドは search です。最後に探したい名前を書きます。"),
    "intro-19": ("追加する前に、ソフトの説明や版を読みたい場面です。ソフト管理の道具に「詳しい情報を見る」を伝えます。",
                 "道具は apt、サブコマンドは show です。最後に調べたい名前を書きます。"),
    "intro-20": ("管理者の許可なしで、ソフト情報の更新を試す場面です。権限が足りないと、どう表示されるかを読みます。",
                 "道具は apt、更新を意味するサブコマンドは update です。sudo は付けません。"),
    "intro-21": ("今度は管理者として、ソフト情報の一覧を更新する場面です。先ほどの操作の前に、許可を借りる言葉を付けます。",
                 "sudo の後ろに、apt と、更新を意味する update を続けます。"),
    "intro-22": ("ソフト本体を追加する場面です。システムを変える操作なので、管理者の許可が要ります。",
                 "sudo を前に付け、apt に「追加する」を意味する install と、追加するソフトの名前を伝えます。"),
    "intro-23": ("追加したソフトを実際に動かして、ディレクトリのつながりを見る場面です。ソフトは名前でそのまま呼び出せます。",
                 "追加したのは、英語で「木」を意味する単語と同じ名前のソフトです。小文字4文字で、引数なしで実行できます。"),
    "intro-24": ("復習です。住所（パス）を表示する短いコマンドを思い出しましょう。",
                 "print working directory（作業中の場所を表示する）の頭文字を並べた、小文字3文字のコマンドです。"),

    "basic-01": ("操作の前に、今いる場所を確かめたい場面です。住所を表示する道具を思い出しましょう。",
                 "print working directory（作業中の場所を表示する）の頭文字を並べた、小文字3文字のコマンドです。引数は要りません。"),
    "basic-02": ("作業用の入れ物（ディレクトリ）を新しく作りたい場面です。",
                 "道具は mkdir です。後ろに、課題文にある名前を書きます。"),
    "basic-03": ("今いる場所を、作ったディレクトリの中へ変えたい場面です。",
                 "ls でメモ用ディレクトリの名前を確かめ、cd の後ろに見つけた名前を書きます。"),
    "basic-04": ("中身が空のファイルを作りたい場面です。ファイルを作る道具を思い出しましょう。",
                 "道具は touch です。後ろに、ファイル名（拡張子 .txt を含む）を書きます。"),
    "basic-05": ("画面に表示するはずの文字を、ファイルへ保存したい場面です。表示の向きを、記号でファイルへ変えます。",
                 "表示する道具 echo に文字を渡し、半角の > の後ろに保存先のファイル名を書きます。"),
    "basic-06": ("保存した文章を、画面に出して確かめたい場面です。",
                 "ls でメモの名前を確かめ、cat の後ろに見つけた名前を書きます。"),
    "basic-07": ("今ある文章を消さずに、末尾へ1行足したい場面です。上書きではなく追加する記号を使います。",
                 "echo に文字を渡し、半角の >> の後ろにファイル名を書きます。"),
    "basic-08": ("追記したあとも、最初の行が残っているかを読んで確かめる場面です。",
                 "ファイルの中身を表示する道具は cat です。"),
    "basic-09": ("元のファイルを残したまま、同じ中身の別ファイルを作りたい場面です。",
                 "ls で元のメモを探します。cp は元の名前、コピー先の名前の順です。コピー先の名前は課題の指定を使います。"),
    "basic-10": ("コピー後に、元とコピーの両方があるかを名前の一覧で確かめる場面です。",
                 "英語の list（一覧にする）の頭2文字で、小文字の l で始まります。"),
    "basic-11": ("ファイルの名前を変えたい場面です。同じ場所で、別の名前へ「移動」させる考え方です。",
                 "ls でバックアップの現在名を確かめます。mv は今の名前、新しい名前の順です。新しい名前は課題の指定を使います。"),
    "basic-12": ("ファイルの中から、特定の文字を含む行だけを取り出したい場面です。",
                 "ls でメモの名前を確かめます。grep は探す文字、ファイル名の順に並べます。"),
    "basic-13": ("ファイルが何行あるかを数えたい場面です。数える道具に、行数を指定するオプションを付けます。",
                 "ls で対象のメモを見つけます。wc に行数の -l を付け、最後にその名前を書きます。"),
    "basic-14": ("名前だけでなく、権限や大きさなどの詳しい情報を見たい場面です。一覧の道具に「詳しく」を指示します。",
                 "ls で対象のコピーを探し、詳しい形式の -l で情報を表示します。必要なら一覧を見て対象を確かめましょう。"),
    "basic-15": ("notes の中での作業を終えて、ひとつ上のディレクトリへ戻る場面です。",
                 "change directory（場所を変える）の頭文字を並べた、小文字2文字のコマンドです。ひとつ上を表す記号は、半角のドット2つです。"),
    "basic-16": ("スクリプトを実行できるように、許可を足したい場面です。権限を変える道具を使います。",
                 "ls でスクリプトの名前を確かめます。chmod で所有者 u に実行 x を足す指定を + でつなぎます。"),
    "basic-17": ("権限を変えたあと、実際に変わったかを詳しい一覧で確かめる場面です。",
                 "ls -l で詳しい一覧を表示し、実行許可を付けたスクリプトの行を確認します。"),
    "basic-18": ("ls でメモ用のディレクトリを探します。中の一覧を見て、案内の資料を読んで役割を確かめます。",
                 "資料で元とコピーの名前が分かったら、rm の後ろにコピーのパスを指定します。cd で中へ移動した場合は、その場所からのパスを使えます。"),
    "basic-19": ("移動せずに、別のディレクトリの中の名前を一覧で見たい場面です。",
                 "道具は ls です。後ろに、中を見たいディレクトリの名前を書きます。"),
    "basic-20": ("追加したいソフトを、名前で探す場面です。検索は情報を見るだけの操作です。",
                 "道具は apt、サブコマンドは search です。最後に探したい名前を書きます。"),
    "basic-21": ("検索したソフトの説明を読んで、目的に合うか確かめる場面です。",
                 "道具は apt、サブコマンドは show です。最後にソフトの名前を書きます。"),
    "basic-22": ("ソフト本体を追加する場面です。システムを変える操作なので、管理者の許可を借ります。",
                 "sudo を前に付け、apt に、追加を意味する install と、ソフトの名前を伝えます。"),
    "basic-23": ("ディレクトリとファイルのつながりを、枝分かれの図で見たい場面です。先ほど追加したソフトを使います。",
                 "追加したソフトは、英語で「木」を意味する単語と同じ名前です。小文字4文字で、引数なしでそのまま実行します。"),
    "basic-24": ("追加したソフトを取り除く場面です。追加と同じく、システムを変える操作です。",
                 'apt remove 名前で取り除きます。システム変更には sudo を前に付け、対象に課題のソフト名を指定します。'),
    "basic-25": ("使い方を忘れたときに、コマンド自身に説明を表示させる場面です。",
                 "道具は ls です。後ろにマイナス2つ（--）に続けて、助けを意味する英語を付けます。"),
    "basic-26": ("コマンドの説明書を、詳しく読みたい場面です。説明書を開く専用の道具があります。",
                 "道具は man です。後ろに、調べたいコマンド名を書きます。"),
    "basic-27": ("長いファイルの、先頭だけを少し読みたい場面です。",
                 "ls で対象の長いファイルを探します。head に -n と行数を付け、最後に見つけた名前を書きます。"),
    "basic-28": ("ログの最後の部分だけを、少し読みたい場面です。",
                 "ls でログを探します。tail に -n と行数を付け、最後に見つけた名前を書きます。"),
    "basic-29": ("場所が分からないファイルを、名前から探したい場面です。探す起点と、名前の条件が必要です。",
                 "道具は find です。起点は今いる場所を表す . で、続けて -name の後ろに名前を書きます。"),
    "basic-30": ("これまでに入力したコマンドを、見返したい場面です。",
                 "英語で「履歴」を意味する単語と同じ名前の、小文字7文字のコマンドです。引数は要りません。"),
    "basic-31": ("終了コードが失敗を表す場面を作りたいので、実行すると失敗だけを返すコマンドを使います。",
                 "英語で「偽」を意味する単語と同じ名前の、小文字5文字のコマンドです。引数は要りません。"),
    "basic-32": ("直前の終了コードを、画面に表示したい場面です。値を持つ特別な記号を、表示の道具に渡します。",
                 "表示の道具 echo に、直前の終了コードを表す記号 $? を渡します。"),
    "basic-33": ("いま操作している側のコンピューター名を確かめたい場面です。",
                 "host（ホスト）と name（名前）をつなげた、小文字8文字のコマンドです。引数は要りません。"),
    "basic-34": ("別のコンピューターへ暗号化して接続したい場面です。ユーザー名と接続先を、記号でつなぎます。",
                 "道具は ssh です。ユーザー名、@、接続先の順に、ひとまとまりで書きます。"),
    "basic-35": ("指紋が正しいか分からない状態です。確認できない相手には、進まないという答えを返します。",
                 "確認の質問には「はい」「いいえ」のどちらかで答えます。ここは、いいえを表す短い英語です。"),
    "basic-36": ("接続の前に、管理者から受け取った指紋をファイルから読む場面です。",
                 "ls で指紋の記録を探し、cat の後ろに見つけた名前を書きます。"),
    "basic-37": ("もう一度、同じ接続先へ接続を始め、表示される指紋を比べる場面です。",
                 "道具は ssh です。ユーザー名@接続先の形で、前回と同じ宛先を書きます。"),
    "basic-38": ("指紋が事前の情報と一致しているので、確認の質問に、進むという答えを返す場面です。",
                 "答えは「はい」を表す、短い英語の3文字です。"),
    "basic-39": ("接続後に、どちらのコンピューターを操作しているかを確かめる場面です。",
                 "host（ホスト）と name（名前）をつなげた、小文字8文字のコマンドです。"),
    "basic-40": ("接続先で、今いる場所の住所を確かめる場面です。",
                 "print working directory（作業中の場所を表示する）の頭文字を並べた、小文字3文字のコマンドです。"),
    "basic-41": ("接続先にあるファイルの中身を、読みたい場面です。",
                 "接続先で ls を使って対象を探し、cat で見つけたファイルを読みます。"),
    "basic-42": ("接続先での作業を終えて、手元側へ戻りたい場面です。",
                 "英語で「出る・終了する」を意味する、小文字4文字のコマンドです。"),
    "basic-43": ("まず手元に用意された鍵を探し、接続に必要な指定を整理しましょう。",
                 "普通の一覧に見えないものもあります。以前に習った ls -a を使ってみましょう。",
                 '見つけたフォルダは ls フォルダ名で中身を調べます。鍵は、そのフォルダ名も含むパスで指定します。',
                 "接続の道具は ssh です。-i の後ろに見つけた鍵のパス、-p の後ろに課題で指定されたポート番号を書きます。",
                 '宛先はユーザー名@接続先の形です。課題文にあるユーザー名とサーバー名を組み合わせます。'),
    "basic-44": ("鍵やポートを指定して接続した場合も、終えるときの操作は同じです。",
                 "英語で「出る・終了する」を意味する、小文字4文字のコマンドです。ポートや鍵を指定した場合も同じです。"),
    "basic-45": ("手元のファイルを、SSHで相手側へコピーしたい場面です。リモート側の指定にはコロン : を使います。",
                 'ls で手元の転送用メモを探します。scp はコピー元、コピー先の順で、リモート側はユーザー名@接続先:パスの形です。'),
    "basic-46": ("接続先のファイルを、手元へ受け取りたい場面です。コピー元がリモート側になります。",
                 "道具は scp です。先にリモート側（ユーザー名@接続先:パス）、後ろに手元の保存先を書きます。"),
    "basic-47": ("許可されていないユーザーで接続して、認証エラーを読む場面です。",
                 "道具は ssh です。ユーザー名に guest を使い、ユーザー名@接続先の形で書きます。"),
    "basic-48": ("SSHが動いていないポートを指定して、接続拒否の表示を読む場面です。",
                 "道具は ssh です。-p の後ろに 9999、最後にユーザー名@接続先を書きます。"),
    "basic-49": ("入っていないかもしれないエディタで、ファイルを開こうとしてみる場面です。エラーも手がかりになります。",
                 "エディタの名前は vim です。後ろにファイル名を書きます。"),
    "basic-50": ("インストールの前に、取得できるソフトの情報一覧を最新にする場面です。管理者の許可を借ります。",
                 "sudo を前に付け、apt に、更新を意味する update を伝えます。"),
    "basic-51": ("入れる前に、そのソフトが何かを説明で確かめる場面です。",
                 "道具は apt です。説明を見る show か、名前で探す search を使い、最後にソフト名を書きます。"),
    "basic-52": ("確かめたソフトを追加する場面です。システムを変えるので、管理者の許可を借ります。",
                 "sudo の後ろに apt、追加を意味する install、そしてソフトの名前を続けます。"),
    "basic-53": ("入れたソフトが、実際に使えるかを確かめる場面です。確かめ方は複数あります。",
                 "which は実行ファイルの置き場所を表示します。調べる対象は課題にあるソフトです。"),
    "basic-46": ("training-server に learner として ssh 接続し、ls で受信用のメモを探します。cat で中身を確かめてから exit で手元へ戻ります。",
                 'scp の順番はコピー元、コピー先です。接続先のファイルは learner@training-server:見つけたパスとし、手元側は課題で指定された received.txt にします。'),
    "basic-54": ("エディタで、新しいファイルを開く場面です。エディタの名前の後ろに、ファイル名を書きます。",
                 "エディタの名前は vim です。後ろに、開きたいファイル名を書きます。"),
    "basic-55": ("文字を書けるモードに切り替える場面です。キーを1文字押すだけで切り替わります。",
                 "「挿入」を意味する英語の頭文字、1文字を入力します。"),
    "basic-56": ("入力モードなので、書いた文字がそのままファイルに入ります。好きな日本語の文を1行書いて Enter を押します。",
                 "自由に書いて構いません。ただし hint などの操作の言葉や、コマンド名だけの入力は避け、4文字以上の文にします。"),
    "basic-57": ("入力モードから、命令を出すモードへ戻る場面です。キーボードの特別なキーを使います。",
                 "キーボードの左上にあるキーと同じ名前です。この練習では、そのキー名を小文字3文字で入力しても同じ扱いになります。"),
    "basic-58": ("保存と終了を、1つの命令でまとめて行う場面です。命令はコロンで始まります。",
                 "コロンの後に、保存（write）と終了（quit）を表す文字を並べます。"),
    "basic-59": ("保存された文章を、ターミナルで読んで確かめる場面です。",
                 "ls で保存した文章のファイルを探し、cat で中身を表示します。"),
    "basic-60": ("変更を保存しないまま、普通の終了命令を試して、止められる様子を見る場面です。",
                 "命令はコロンで始め、終了（quit）を表す1文字を続けます。"),
    "basic-61": ("変更を捨てると分かったうえで、強制的に終了する場面です。終了の命令に、強制を表す記号を付けます。",
                 "コロン、終了（quit）を表す1文字、強制を表す ! の順に続けます。"),
    "basic-62": ("カーソルのある行を、まるごと消したい場面です。ノーマルモードの命令を使います。",
                 "削除（delete）の頭文字を、2回続けて入力します。"),
    "basic-63": ("直前の変更を、元に戻したい場面です。",
                 "取り消し（undo）の頭文字を、小文字1文字で入力します。"),
    "basic-64": ("ファイルの中から、文字を検索してカーソルを動かす場面です。",
                 "ノーマルモードで、半角のスラッシュ / の後ろに、探す文字を続けます。"),
    "basic-65": ("閉じずに、保存だけしたい場面です。",
                 "コロンの後に、保存（write）を表す1文字を書きます。"),
    "basic-66": ("保存が済んでいるので、そのまま閉じる場面です。",
                 "コロンの後に、終了（quit）を表す1文字を書きます。"),
}
for step in INTRO + BASIC:
    step["hints"] = [*_HINTS[step["id"]], "入力例: " + step["command"]]

from curriculum.units import expert_lessons  # noqa: E402

LESSONS = {"intro": INTRO, "basic": BASIC, "advanced": ADVANCED, "expert": expert_lessons()}

# 接続方法や転送元のパス表記を固定せず、接続・転送が実際にできた状態を確認する。
BASIC[33]["goal"] = lambda t: t.progress["ssh_pending"] and not t.progress["remote"]
BASIC[36]["goal"] = lambda t: t.progress["ssh_pending"] and not t.progress["remote"]
BASIC[37]["goal"] = lambda t: t.progress["remote"] and not t.progress["ssh_pending"]
BASIC[41]["goal"] = lambda t: not t.progress["remote"]
BASIC[42]["goal"] = lambda t: t.progress["remote"] and t.progress["ssh_known"]
BASIC[43]["goal"] = lambda t: not t.progress["remote"]
BASIC[44]["goal"] = lambda t: (t._side_path("/home/learner/upload.txt", True).read_text(encoding="utf-8")
                               == t._side_path("/home/learner/note.txt", False).read_text(encoding="utf-8")
                               == "手元側から送る練習用メモです。\n")
BASIC[45]["goal"] = lambda t: (lesson_path(t, "received.txt").read_text(encoding="utf-8")
                               == t._side_path("/home/learner/download.txt", True).read_text(encoding="utf-8")
                               == "接続先から受け取る練習用メモです。\n")
BASIC[44]["remote_files"] = {"upload.txt": ""}
