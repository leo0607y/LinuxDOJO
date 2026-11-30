# Copyright (c) 2026 leo0607y
"""課題ごとの結果形式と、段階ヒントの補足。

文字の桁揃えや特定エディタへの依存を、達成条件と取り違えない。
ファイル本文・数値・必要な順序など、問題が要求する条件は引き続き検査する。
"""
import difflib

COUNT_OUTPUTS = {
    'fes-drills-01': ['count.txt'], 'fes-drills-07': ['ranking.txt'],
    'fes-drills-12': ['visitors.txt'], 'fes-drills-17': ['status.txt'],
    'fes-drills-18': ['top404.txt'], 'fes-drills-25': ['logcount.txt'],
    'fes-logs-02': ['error_count.txt'], 'fes-logs-06': ['line_counts.txt'],
    'fes-logs-12': ['total_errors.txt'], 'fes-logs-13': ['status_count.txt'],
    'fes-logs-14': ['top_ip.txt'], 'fes-logs-15': ['hourly.txt'],
    'fes-logs-16': ['failed_users.txt'], 'fes-logs-18': ['store_rank.txt'],
    'fes-logs-20': ['report.txt'], 'fes-logs-23': ['incident.txt'],
    'fes-logs-24': ['peak.txt'],
    'fes-logs-21': ['attack_top.txt'], 'fes-logs-22': ['item_rank.txt'],
    'fes-system-13': ['count.txt'], 'fes-incident-10': ['error-count.txt'],
    'fes-incident-11': ['top-ip.txt'], 'fes-incident-12': ['peak.txt'],
    'fes-incident-19': ['error-rank.txt'], 'fes-incident-21': ['rank.txt'],
    'fes-incident-23': ['suspect.txt'], 'fes-incident-24': ['rank.txt'],
    'fes-scenarios-08': ['count.txt'], 'fes-scenarios-09': ['top.txt'],
}
NUMBERED_OUTPUTS = {
    'fes-drills-04': ['errlines.txt'], 'fes-config-15': ['report.txt'],
    'fes-incident-07': ['errors.txt'], 'fes-incident-19': ['errors.txt'],
    'fes-incident-21': ['server-errors.txt'],
}
# エディタの練習方法は解説に残し、完成した内容の判定は作成方法から独立させる。
OPTIONAL_EDITOR = {
    'fes-config-01', 'fes-config-10', 'fes-config-18', 'fes-config-20',
    'fes-config-24', 'fes-sample_ops-01', 'fes-incident-20', 'fes-incident-24',
}
# 旧版で「vimを使わなかった」だけを理由に不正解にしていた、実際には正しい手順。
RECLASSIFIED_ALTERNATIVES = {
    'fes-config-01': [0], 'fes-config-18': [0], 'fes-config-02': [1],
    'fes-drills-04': [1], 'fes-incident-07': [2],
}


def _specific_hints(scenario):
    hints = []
    changed = []
    for name, expected in scenario.get('expected_files', {}).items():
        before = scenario.get('files', {}).get(name)
        if before is not None and before != expected:
            removed = [line[2:] for line in difflib.ndiff(before.splitlines(), expected.splitlines()) if line.startswith('- ')]
            added = [line[2:] for line in difflib.ndiff(before.splitlines(), expected.splitlines()) if line.startswith('+ ')]
            pieces = []
            if removed:
                pieces.append('変更対象の元の行は ' + ' / '.join(repr(x) for x in removed[:3]))
            if added:
                pieces.append('変更後に必要な行は ' + ' / '.join(repr(x) for x in added[:3]))
            changed.append(name + '：' + '。'.join(pieces))
    if changed:
        hints.append('変更箇所を具体的に確認します。' + '。'.join(changed[:3]) + '。指定以外の行は残してください。')
    outputs = [name for name in scenario.get('expected_files', {}) if name not in scenario.get('files', {})]
    outputs += list(scenario.get('expected_count_files', {})) + list(scenario.get('expected_numbered_files', {}))
    if outputs:
        hints.append('結果の保存先は ' + '、'.join(outputs) + ' です。表示だけで終えず、保存したファイルを読み返して、列・行数・順序が問題文どおりか確認します。')
    modes = scenario.get('expected_modes', {})
    if modes:
        hints.append('権限の最終条件は ' + '、'.join(name + '=' + format(mode, '03o') for name, mode in modes.items()) + ' です。数値指定でも同じ権限になる記号指定でも構いません。内容と権限は別々に確認します。')
    if scenario.get('expected_env'):
        hints.append('環境変数の条件は ' + '、'.join(name + ('を削除' if value is None else '=' + value) for name, value in scenario['expected_env'].items()) + ' です。値をシェル変数に置くだけでなく、子プロセスへ渡す指定も確認します。')
    if scenario.get('process_gone'):
        hints.append('停止する対象は ' + '、'.join(scenario['process_gone']) + ' です。実行名・引数・所有者で対象を区別し、PIDを確認してから停止要求を送ります。対象外のプロセスは残します。')
    if scenario.get('remote_expected_files'):
        hints.append('接続先で必要な保存先は ' + '、'.join(scenario['remote_expected_files']) + ' です。転送元と転送先を先に分けて考え、手元と接続先で同名のファイルを取り違えないようにします。')
    if scenario.get('expected_count_files'):
        hints.append('件数は数値として比較します。先頭の桁揃え用空白は自由ですが、数えた値、対象の名前、問題で指定された並び順は一致させます。')
    if scenario.get('expected_numbered_files'):
        hints.append('必要なのは元ファイルの行番号と対応する本文です。抽出した後に番号を振り直さず、元の行番号を保ってください。')
    return hints


def apply_review(scenario):
    if scenario.get('_review_applied'):
        return
    scenario['_review_applied'] = True
    sid = scenario['id']
    expected = scenario.setdefault('expected_files', {})
    if sid.startswith('fes-logs-') or (sid.startswith('fes-drills-') and int(sid.rsplit('-', 1)[1]) <= 18):
        # 抽出・集計の課題で、入力を壊しても出力だけ合えば通る抜け道を作らない。
        # 追記対象など、明示された変更後の値は既存のexpected_filesを優先する。
        for name, content in scenario.get('files', {}).items():
            expected.setdefault(name, content)
    for schema, selected in (('expected_count_files', COUNT_OUTPUTS), ('expected_numbered_files', NUMBERED_OUTPUTS)):
        for name in selected.get(sid, []):
            if name in expected:
                scenario.setdefault(schema, {})[name] = expected.pop(name)
    if sid == 'fes-scenarios-25':
        scenario['expected_unordered_files'] = {'app.conf': expected.pop('app.conf')}
    if sid == 'fes-drills-24':
        scenario['expected_path_files'] = {'confs.txt': expected.pop('confs.txt')}
    if sid in OPTIONAL_EDITOR:
        scenario['packages'] = [p for p in scenario.get('packages', []) if p != 'vim']
    if sid == 'fes-config-02':
        scenario['checks_commands'] = []
        scenario.setdefault('alt_solutions', []).append(['grep -n db01 hosts.txt | cut -d : -f 1 > db_line.txt'])
    if sid == 'fes-scenarios-20':
        scenario['ordered_commands'][-1].extend([
            "printf '%s\\n' ready > checklist.txt",
            'printf "ready\\n" > checklist.txt',
        ])
        scenario.setdefault('alt_solutions', []).append([
            'df -h', 'free -h', "printf '%s\\n' ready > checklist.txt",
        ])
    if sid == 'fes-scenarios-26':
        scenario['ordered_commands'][0].append('cat backup/app.conf.bak > app.conf')
        scenario.setdefault('alt_solutions', []).append([
            'cat backup/app.conf.bak > app.conf', 'cat app.conf',
        ])
    traps = scenario.get('traps', [])
    indices = RECLASSIFIED_ALTERNATIVES.get(sid, [])
    if indices:
        scenario.setdefault('alt_solutions', []).extend(traps[i] for i in indices)
        scenario['traps'] = [steps for i, steps in enumerate(traps) if i not in indices]
    if sid in OPTIONAL_EDITOR:
        scenario['brief'] = scenario['brief'].replace('（vim はまだありません）', '（編集方法は問いません）')
    details = _specific_hints(scenario)
    hints = scenario.get('hints', [])
    answer = [h for h in hints if h.startswith('入力例:')]
    scenario['hints'] = [h for h in hints if not h.startswith('入力例:')] + details + answer
