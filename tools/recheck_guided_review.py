#!/usr/bin/env python3
# Copyright (c) 2026 leo0607y
"""Re-run unfinished guided review cases without claiming unsupported alternatives passed.

Use --only ID,ID to recheck specific records. Each command starts from a fresh lesson.
This updates only guided.json, saving every twenty records and the final remainder.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import guided

REVIEW = ROOT / 'reviews/learning-quality-2026-11-29/guided.json'
CANDIDATES = {
    'basic-26': ['ls --help'],
    'basic-46': ['scp -P22 learner@training-server:download.txt ./received.txt'],
    'adv-35': ['kill -TERM 845'],
    'ex-archive_find-06': ['tar -c -f backup.tar ./project'],
    'ex-archive_find-07': ['tar -c -z -f backup.tar.gz ./project'],
    'ex-network-15': ['curl -L -s https://example.com/old > ./new.txt'],
    'ex-users-06': ['w | cat'],
    'ex-users-29': ['umask | cat'],
    'ex-users-30': ['umask -S | cat'],
    'ex-users-49': ['sudo visudo -c | cat'],
    'ex-git-03': ['git config --global user.email "learner@example.com"'],
    'ex-git-27': ['git branch feature HEAD'],
    'ex-git-32': ['git merge --ff feature'],
    'ex-git-33': ['git merge --ff-only feature'],
    'ex-git-42': ['git clone https://example.com/team/sample-repo.git ./sample-repo'],
    'ex-git-43': ['git clone https://example.com/team/sample-repo.git ./mycopy'],
}
INVALID_CANDIDATES = {
    ('ex-archive_find-06', 'tar -cf backup.tar /home/learner/project'):
        '絶対パスを保存するtarはproject/以下だけを保存する指定と内容が異なるため、等価別解として扱わない。安全上も模擬tarは絶対パスの格納を拒否する。',
    ('ex-archive_find-07', 'tar -czf backup.tar.gz /home/learner/project'):
        '絶対パスを保存するtarはproject/以下だけを保存する指定と内容が異なるため、等価別解として扱わない。安全上も模擬tarは絶対パスの格納を拒否する。',
}


def attempt(step, line):
    with tempfile.TemporaryDirectory(prefix='dojo-guided-recheck-') as directory:
        terminal = guided.Terminal(Path(directory) / 'practice', {})
        guided.prepare_step(terminal, step, fresh=True)
        initially_solved = guided.goal_met(step, terminal) if step.get('goal') else False
        result = terminal.execute(line)
        return {'command': line, 'accepted': guided.accepted(line, result, step, terminal),
                'code': result.code, 'output': result.output[-500:],
                'initial_unsolved': not initially_solved}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', default='')
    args = parser.parse_args()
    selected = set(filter(None, args.only.split(',')))
    data = json.loads(REVIEW.read_text())
    steps = {step['id']: step for mode in guided.GUIDED_MODES for step in guided.lessons(mode)}
    targets = [key for key, record in data['records'].items()
               if key in selected or not selected and record['status'] != 'verified']

    def save():
        data['updated_at'] = datetime.now(timezone.utc).isoformat()
        data['completed_count'] = sum(r['status'] in ('verified', 'reviewed') for r in data['records'].values())
        data['next_action'] = ('有効な別解の拒否が残るIDを共通エンジン修正後に再試験。固定応答等の独立別解がない課題は限界を個別記録済み。'
                               if any(r['status'] == 'in_progress' for r in data['records'].values()) else
                               '未完了記録なし。共通エンジン変更後の全体監査とブラウザ検証へ。reviewed課題の独立別解に関する限界は各記録を参照。')
        REVIEW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')

    for index, lesson_id in enumerate(targets, 1):
        step, record = steps[lesson_id], data['records'][lesson_id]
        canonical = [attempt(step, line) for line in guided.answers(step)]
        old = record.get('alternative_commands', [])
        commands = list(dict.fromkeys([item['command'] for item in old] + CANDIDATES.get(lesson_id, [])))
        results, issues = [], []
        for line in commands:
            result = attempt(step, line)
            result['declared'] = line in guided.answers(step)
            excluded = INVALID_CANDIDATES.get((lesson_id, line))
            if excluded:
                result.update(equivalent_candidate=False, review=excluded)
            else:
                result['equivalent_candidate'] = True
                if not result['accepted']:
                    issues.append({'command': line, 'code': result['code'],
                                   'issue': '目的を満たす別表現を現行判定が受理しない。共通エンジンの再確認が必要。'})
            results.append(result)
        for result in canonical:
            if not result['accepted'] or not result['initial_unsolved']:
                issues.append({'command': result['command'], 'issue': '代表解/登録解または初期未達成の確認に失敗。'})
        accepted = [result for result in results if result['accepted'] and result['equivalent_candidate']]
        validation = record.setdefault('validation', {})
        validation['latest_recheck'] = {'canonical_and_declared': canonical, 'alternatives': results,
                                        'date': datetime.now(timezone.utc).isoformat()}
        validation['canonical'] = all(item['accepted'] for item in canonical)
        validation['declared_answers_passed'] = sum(item['accepted'] for item in canonical)
        validation['equivalent_alternative_passed'] = bool(accepted)
        validation['alternative_scope'] = ('等価なパス・オプション・引用・別名コマンド等の再試験。全問について別アルゴリズムを確認したものではない。')
        if not commands:
            validation['alternative_note'] = ('独立した別手順は未確認。固定応答や特定ツールの照会・操作を教える課題で、登録解を今回の独立初期状態から再検証した。'
                                               '未確認の独立別解を検証済みとはしない。')
        elif accepted:
            validation.pop('alternative_note', None)
        record['alternative_commands'] = results
        record['remaining_issues'] = issues
        record['status'] = 'in_progress' if issues else 'verified' if accepted else 'reviewed'
        print(lesson_id, record['status'], 'canonical', len(canonical), 'alternatives', len(accepted), 'issues', len(issues), flush=True)
        if index % 20 == 0:
            save()
    save()


if __name__ == '__main__':
    main()
