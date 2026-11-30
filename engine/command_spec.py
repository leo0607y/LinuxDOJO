# Copyright (c) 2026 leo0607y
"""記録として提出されたコマンドを、実行せずに意味の等しい書式と比較する。

対応するプログラムごとに値を取るオプションを明記する。オプションの順序・長短の別・
引用符の違いだけを正規化し、引数の順序、対象、余分な操作は保持する。
"""
from pathlib import PurePosixPath
import re
import shlex

# canonical short/long option -> takes a value
_OPTIONS = {
    'modprobe': {'-n': False, '-v': False, '-r': False},
    'df': {'-h': False, '-H': False, '-i': False, '-T': False},
    'free': {'-h': False, '-m': False, '-g': False},
    'mkdir': {'-p': False, '-m': True, '-v': False},
    'chage': {'-d': True, '-E': True, '-I': True, '-m': True, '-M': True, '-W': True, '-l': False},
    'setfacl': {'-m': True, '-x': True, '-M': True, '-X': True, '-b': False, '-k': False, '-n': False,
                '-d': False, '-R': False, '-L': False, '-P': False, '--set': True, '--test': False},
    'setcap': {'-r': False, '-v': False},
    'ssh-keygen': {'-f': True, '-F': True, '-R': True, '-l': False, '-H': False},
    'certbot': {'--dry-run': False, '--cert-name': True, '--non-interactive': False},
    'flatpak': {'--user': False, '--system': False, '--nofilesystem': True, '--filesystem': True},
    'snap': {},
    'postqueue': {'-f': False, '-p': False},
}
_ALIASES = {
    'modprobe': {'--dry-run': '-n', '--verbose': '-v', '--remove': '-r'},
    'df': {'--human-readable': '-h', '--si': '-H', '--inodes': '-i', '--print-type': '-T'},
    'free': {'--human': '-h', '--mebi': '-m', '--gibi': '-g'},
    'mkdir': {'--parents': '-p', '--mode': '-m', '--verbose': '-v'},
    'chage': {'--lastday': '-d', '--expiredate': '-E', '--inactive': '-I', '--mindays': '-m',
              '--maxdays': '-M', '--warndays': '-W', '--list': '-l'},
    'setfacl': {'--modify': '-m', '--remove': '-x', '--modify-file': '-M', '--remove-file': '-X',
               '--remove-all': '-b', '--remove-default': '-k', '--no-mask': '-n', '--default': '-d',
               '--recursive': '-R', '--logical': '-L', '--physical': '-P'},
}


def _value(program, option, value):
    if program == 'chage' and re.fullmatch(r'-?\d+', value):
        return str(int(value))
    if program == 'setfacl' and option in ('-m', '--set'):
        fields = []
        for entry in value.split(','):
            parts = entry.split(':')
            if parts[0] in ('mask', 'user', 'group', 'other'):
                parts[0] = {'mask': 'm', 'user': 'u', 'group': 'g', 'other': 'o'}[parts[0]]
            if parts and (re.fullmatch(r'[r-][w-][x-]', parts[-1]) or (re.fullmatch(r'[rwx]{1,3}', parts[-1]) and len(set(parts[-1])) == len(parts[-1]))):
                parts[-1] = ''.join(c for c in 'rwx' if c in parts[-1]) or '---'
            fields.append(':'.join(parts))
        return ','.join(sorted(fields))
    return value


def canonical_command(command):
    """対応外の書式は保守的に単語列を返す。シェルの実行は一切行わない。"""
    if not isinstance(command, str):
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    if not words:
        return None
    original_words = list(words)
    if words[0] == 'sudo' and len(words) > 1 and not words[1].startswith('-'):
        words = words[1:]
    executable = PurePosixPath(words[0])
    if '/' in words[0] and str(executable.parent) not in ('/bin', '/sbin', '/usr/bin', '/usr/sbin'):
        return tuple(words)
    program = executable.name
    if program not in _OPTIONS:
        return tuple(original_words)
    spec = _OPTIONS[program]
    aliases = _ALIASES.get(program, {})
    options, operands, index, literal = [], [], 1, False
    while index < len(words):
        word = words[index]
        if word == '--' and not literal:
            literal = True
            index += 1
            continue
        if word.startswith('-') and not literal:
            option, equals, attached = word.partition('=')
            option = aliases.get(option, option)
            if option not in spec and len(word) > 2 and word[:2] in spec and spec[word[:2]]:
                option, attached, equals = word[:2], word[2:], '='
            if option not in spec:
                if word.startswith('-') and not word.startswith('--') and len(word) > 2 and all('-' + letter in spec and not spec['-' + letter] for letter in word[1:]):
                    options.extend(('-' + letter, '') for letter in word[1:])
                    index += 1
                    continue
                return tuple(words)
            if spec[option]:
                if not equals:
                    index += 1
                    if index >= len(words):
                        return None
                    attached = words[index]
                options.append((option, _value(program, option, attached)))
            elif equals:
                return None
            else:
                options.append((option, ''))
        else:
            if program == 'setcap':
                match = re.fullmatch(r'(cap_[a-z_]+)(?:=\+?|\+)([eip]+)', word)
                if match and len(set(match[2])) == len(match[2]):
                    word = match[1] + '=' + ''.join(sorted(set(match[2])))
            operands.append(word)
        index += 1
    return program, tuple(sorted(options)), tuple(operands)


def command_equivalent(candidate, expected):
    actual, wanted = canonical_command(candidate), canonical_command(expected)
    return actual is not None and wanted is not None and actual == wanted


def normalized_words(command):
    """既存の計画書判定へ渡す、対応済みコマンドの正規化した単語列。"""
    canonical = canonical_command(command)
    if canonical is None:
        return []
    if len(canonical) == 3 and isinstance(canonical[1], tuple) and isinstance(canonical[2], tuple):
        program, options, operands = canonical
        return [program, *[word for option, value in options for word in ((option, value) if value else (option,))], *operands]
    return list(canonical)


def declared_shell_options(text):
    """setの分割/結合・長い名前を同じオプションとして読む。コマンドは実行しない。"""
    flags = set()
    aliases = {'errexit': 'e', 'nounset': 'u'}
    for line in text.splitlines():
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=';&|')
            lexer.whitespace_split = True
            words = list(lexer)
        except ValueError:
            continue
        commands, current = [], []
        for word in words + [';']:
            if word in (';', '&&', '||', '|', '&'):
                commands.append(current)
                current = []
            else:
                current.append(word)
        for words in commands:
            if words[:1] != ['set']:
                continue
            index = 1
            while index < len(words):
                word = words[index]
                if word in ('-o', '+o') and index + 1 < len(words):
                    name = aliases.get(words[index + 1], words[index + 1])
                    (flags.add if word == '-o' else flags.discard)(name)
                    index += 2
                    continue
                if re.fullmatch(r'[-+][a-zA-Z]+', word):
                    letters = word[1:]
                    if letters.endswith('o') and index + 1 < len(words):
                        name = aliases.get(words[index + 1], words[index + 1])
                        (flags.add if word[0] == '-' else flags.discard)(name)
                        letters = letters[:-1]
                        index += 1
                    for name in letters:
                        (flags.add if word[0] == '-' else flags.discard)(name)
                index += 1
    return flags


def plan_commands(text):
    """計画書の改行・;・&&を、引用されたスクリプトを壊さず操作順へ分ける。"""
    commands, start, index, quote, needs_command = [], 0, 0, None, False
    while index < len(text):
        char = text[index]
        if char == '\\' and quote != "'":
            index += 2
            continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote else char
        elif quote is None:
            delimiter = text[index:index + 2] if text[index:index + 2] == '&&' else char if char in ';\n' else ''
            if delimiter:
                command = text[start:index].strip()
                if command and not command.startswith('#'):
                    commands.append(command)
                    needs_command = delimiter == '&&'
                elif delimiter != '\n':
                    raise ValueError('区切り記号の前後にコマンドを書いてください。')
                index += len(delimiter)
                start = index
                continue
        index += 1
    if quote:
        raise ValueError('コマンドの引用符が閉じていません。')
    command = text[start:].strip()
    if command and not command.startswith('#'):
        commands.append(command)
    elif needs_command:
        raise ValueError('&& の後ろにコマンドを書いてください。')
    return commands


def acl_entries(text):
    """getfacl/setfacl形式のACLを、行順・長短名・権限文字順に依存せず比較する。"""
    entries = {}
    for line in text.splitlines():
        line = line.partition('#')[0].strip()
        for entry in line.split(','):
            entry = entry.strip()
            if not entry:
                continue
            words = entry.split(':')
            default = words[0] in ('d', 'default')
            if default:
                words = words[1:]
            if not words:
                return None
            kind = {'user': 'u', 'group': 'g', 'mask': 'm', 'other': 'o'}.get(words[0], words[0])
            if len(words) == 2 and kind in ('m', 'o'):
                words.insert(1, '')
            if len(words) != 3 or kind not in ('u', 'g', 'm', 'o') or not words[-1] or not set(words[-1]) <= set('rwx-'):
                return None
            permission = words[-1]
            if not (re.fullmatch(r'[r-][w-][x-]', permission) or (re.fullmatch(r'[rwx]{1,3}', permission) and len(set(permission)) == len(permission))):
                return None
            identity = default, kind, words[1]
            if identity in entries:
                return None
            entries[identity] = ''.join(c for c in 'rwx' if c in words[-1])
    return tuple(sorted(entries.items()))
