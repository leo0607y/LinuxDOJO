# Copyright (c) 2026 leo0607y
"""Bounded, virtual shell evaluator for the script-writing exercises.

This is deliberately not Bash: it supports the documented exercise subset and
never starts a process or reads the host filesystem. Unsupported syntax is
reported separately from behavior that fails an exercise's test cases.
"""
from dataclasses import dataclass
from functools import lru_cache
import ast
import fnmatch
import json
import posixpath
import re


class UnsupportedScript(ValueError):
    pass


class ScriptLimit(ValueError):
    pass


@dataclass
class Result:
    output: str = ""
    error: str = ""
    code: int = 0
    stop: bool = False


def _merge(first, second):
    output, error = first.output + second.output, first.error + second.error
    if len(output) + len(error) > 65536:
        raise ScriptLimit("出力が上限（64 KiB）を超えました。")
    return Result(output, error, second.code, second.stop)


def _balanced(source, start, opening, closing):
    depth, index, quote = 1, start + len(opening), None
    while index < len(source):
        char = source[index]
        if char == "\\" and quote != "'":
            index += 2
            continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote else char
        elif quote is None:
            if source.startswith(opening, index):
                depth += 1; index += len(opening); continue
            if source.startswith(closing, index):
                depth -= 1
                if depth == 0:
                    return index + len(closing)
                index += len(closing); continue
        index += 1
    raise UnsupportedScript("引用符または括弧が閉じていません。")


def _tokens(source):
    if len(source) > 16384:
        raise ScriptLimit("スクリプトが上限（16 KiB）を超えました。")
    words, current, quote, index = [], [], None, 0
    def flush():
        if current:
            words.append("".join(current)); current.clear()
    while index < len(source):
        char = source[index]
        if char == "\\" and quote != "'":
            if index + 1 >= len(source):
                raise UnsupportedScript("末尾のバックスラッシュの後ろに文字がありません。")
            if source[index + 1] != "\n": current.append(source[index:index + 2])
            index += 2; continue
        if char in "'\"" and quote in (None, char):
            quote = None if quote else char
            current.append(char); index += 1; continue
        if quote != "'" and source.startswith("$(", index):
            opening, closing = ("$((", "))") if source.startswith("$((", index) else ("$(", ")")
            # Nested ordinary parentheses are used only in arithmetic here.
            if opening == "$((":
                end = source.find("))", index + 3)
                if end < 0: raise UnsupportedScript("算術展開の )) がありません。")
                end += 2
            else:
                end = _balanced(source, index, opening, closing)
            current.append(source[index:end]); index = end; continue
        if quote is None:
            if char == "#" and not current:
                end = source.find("\n", index)
                index = len(source) if end < 0 else end; continue
            if char in " \t\r": flush(); index += 1; continue
            if char in ";\n|&<>":
                descriptor = "".join(current) if char == ">" and "".join(current) in ("1", "2") else ""
                if descriptor: current.clear()
                flush()
                op = ";" if char == "\n" else char
                if index + 1 < len(source) and source[index + 1] == char and char in "|&>":
                    op += char; index += 1
                elif char == ">" and source[index + 1:index + 2] == "&":
                    op += "&"; index += 1
                words.append(descriptor + op); index += 1; continue
            if char in "`()":
                raise UnsupportedScript("この練習の評価器は、関数定義・サブシェル・バッククォートには対応していません。")
        current.append(char); index += 1
    if quote: raise UnsupportedScript("引用符が閉じていません。")
    flush()
    if len(words) > 4096: raise ScriptLimit("単語数が上限を超えました。")
    return words


class _Parser:
    def __init__(self, source): self.words, self.index, self.depth = _tokens(source), 0, 0
    def peek(self): return self.words[self.index] if self.index < len(self.words) else None
    def take(self, expected=None):
        value = self.peek()
        if value is None or expected is not None and value != expected:
            raise UnsupportedScript(f"構文を確認してください（{expected or 'コマンド'} が必要です）。")
        self.index += 1; return value
    def sequence(self, stops=()):
        self.depth += 1
        if self.depth > 40: raise ScriptLimit("条件分岐や繰り返しが深すぎます。")
        items = []
        while self.peek() is not None and self.peek() not in stops:
            if self.peek() == ";": self.take(); continue
            items.append(self.andor())
            if self.peek() == ";": self.take()
            elif self.peek() is not None and self.peek() not in stops:
                raise UnsupportedScript(f"この構文には対応していません: {self.peek()}")
        self.depth -= 1
        return ("sequence", items)
    def andor(self):
        node = self.pipeline()
        while self.peek() in ("&&", "||"):
            op = self.take()
            while self.peek() == ";": self.take()
            node = ("andor", op, node, self.pipeline())
        return node
    def pipeline(self):
        stages = [self.command()]
        while self.peek() == "|": self.take(); stages.append(self.command())
        return stages[0] if len(stages) == 1 else ("pipeline", stages)
    def command(self):
        head = self.peek()
        if head == "!": self.take(); return ("not", self.command())
        if head == "if":
            self.take(); condition = self.sequence(("then",)); self.take("then")
            yes = self.sequence(("else", "elif", "fi")); no = ("sequence", [])
            if self.peek() == "else": self.take(); no = self.sequence(("fi",))
            elif self.peek() == "elif":
                self.words[self.index] = "if"; no = self.command()
                return self.redirect(("if", condition, yes, no))
            self.take("fi"); return self.redirect(("if", condition, yes, no))
        if head == "for":
            self.take(); name = self.take()
            if not re.fullmatch(r"[A-Za-z_]\w*", name): raise UnsupportedScript("for の変数名を確認してください。")
            values = ['"$@"']
            if self.peek() == "in":
                self.take(); values = []
                while self.peek() not in (None, ";", "do"): values.append(self.take())
            while self.peek() == ";": self.take()
            self.take("do"); body = self.sequence(("done",)); self.take("done")
            return self.redirect(("for", name, values, body))
        if head == "while":
            self.take(); condition = self.sequence(("do",)); self.take("do")
            body = self.sequence(("done",)); self.take("done")
            return self.redirect(("while", condition, body))
        words = []
        if head == "[[":
            while self.peek() is not None:
                word = self.take(); words.append(word)
                if word == "]]": break
            if words[-1:] != ["]]"]: raise UnsupportedScript("[[ の末尾に ]] が必要です。")
        else:
            while self.peek() is not None and self.peek() not in (";", "|", "&&", "||", "&", "then", "do", "done", "else", "fi", "elif"):
                words.append(self.take())
        if not words: raise UnsupportedScript("実行するコマンドがありません。")
        return ("simple", words)
    def redirect(self, node):
        redirs = []
        while self.peek() in ("<", ">", ">>", "1>", "2>", "2>>", ">&", "1>&", "2>&"):
            redirs.append((self.take(), self.take()))
        return ("redirect", node, redirs) if redirs else node


class _Input:
    def __init__(self, text=""): self.text, self.index = text, 0
    def read(self):
        if self.index >= len(self.text): return None, False
        end = self.text.find("\n", self.index)
        if end < 0: value, self.index = self.text[self.index:], len(self.text); return value, False
        value, self.index = self.text[self.index:end], end + 1
        return value, True
    def remaining(self): return self.text[self.index:]


class _Shell:
    def __init__(self, case):
        self.args, self.vars = list(case.get("args", [])), dict(case.get("env", {}))
        self.files = {self.path(k): v for k, v in case.get("files", {}).items()}
        self.directories = {".", "/tmp", *[self.path(p) for p in case.get("directories", [])]}
        for name in self.files:
            parent = posixpath.dirname(name)
            while parent and parent not in self.directories:
                self.directories.add(parent); parent = posixpath.dirname(parent)
        self.status, self.steps, self.nounset, self.trap = 0, 0, False, None
        self.mktemp_fails, self.temp_count = bool(case.get("mktemp_fails")), 0
        self.substitution_status = None
    @staticmethod
    def path(name): return posixpath.normpath(name)
    def tick(self):
        self.steps += 1
        if self.steps > 4000: raise ScriptLimit("実行回数が上限を超えました。無限ループがないか確認してください。")
    def variable(self, name, default=None, empty=False):
        if name == "?": return str(self.status)
        if name == "#": return str(len(self.args))
        if name in ("@", "*"): return " ".join(self.args)
        if name.isdigit(): value = self.args[int(name) - 1] if 0 < int(name) <= len(self.args) else None
        else: value = self.vars.get(name)
        if value is None or empty and not value:
            if default is not None: return default
            if self.nounset: raise UnsupportedScript("未設定の変数を参照しました。既定値または入力の確認が必要です。")
        return value or ""
    def arithmetic(self, text):
        text = re.sub(r"\$([A-Za-z_]\w*)", r"\1", text)
        try: tree = ast.parse(text.strip(), mode="eval")
        except SyntaxError: raise UnsupportedScript("この算術式には対応していません。")
        def evaluate(node):
            if isinstance(node, ast.Expression): return evaluate(node.body)
            if isinstance(node, ast.Constant) and type(node.value) is int: return node.value
            if isinstance(node, ast.Name): return int(self.vars.get(node.id, "0"))
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
                return -evaluate(node.operand) if isinstance(node.op, ast.USub) else evaluate(node.operand)
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)):
                a, b = evaluate(node.left), evaluate(node.right)
                if isinstance(node.op, ast.Add): return a+b
                if isinstance(node.op, ast.Sub): return a-b
                if isinstance(node.op, ast.Mult): return a*b
                if isinstance(node.op, (ast.Div, ast.FloorDiv)): return a//b
                return a%b
            raise UnsupportedScript("この算術式には対応していません。")
        try: value = evaluate(tree)
        except (ValueError, ZeroDivisionError): raise UnsupportedScript("算術式の値を確認してください。")
        if abs(value) > 10**12: raise ScriptLimit("算術式の値が大きすぎます。")
        return str(value)
    def expand(self, raw, glob=True):
        if raw in ('"$@"', '"${@}"'): return self.args[:]
        output, quote, index, protected = [], None, 0, False
        while index < len(raw):
            char = raw[index]
            if char == "\\" and quote != "'" and index + 1 < len(raw):
                following = raw[index+1]
                if quote == '"' and following not in '$`"\\': output.append(char)
                output.append(following); protected = True; index += 2; continue
            if char in "'\"" and quote in (None, char):
                quote = None if quote else char; protected = True; index += 1; continue
            if char == "$" and quote != "'":
                if raw.startswith("$((", index):
                    end = raw.find("))", index+3)
                    if end < 0: raise UnsupportedScript("算術展開の末尾がありません。")
                    output.append(self.arithmetic(raw[index+3:end])); index=end+2; continue
                if raw.startswith("$(", index):
                    end = _balanced(raw,index,"$(",")")
                    nested = _Parser(raw[index+2:end-1]); result=self.run(nested.sequence())
                    if nested.peek() is not None: raise UnsupportedScript("コマンド置換を確認してください。")
                    output.append(result.output.rstrip("\n")); self.substitution_status=result.code; index=end; continue
                if raw.startswith("${",index):
                    end=raw.find("}",index+2)
                    if end<0: raise UnsupportedScript("変数展開の } がありません。")
                    expression=raw[index+2:end]
                    match=re.fullmatch(r"([A-Za-z_]\w*|[0-9]+|[@*?#])(?:(:-|-)(.*))?",expression)
                    if not match: raise UnsupportedScript("この変数展開には対応していません。")
                    output.append(self.variable(match[1],match[3],match[2]==":-")); index=end+1; continue
                match=re.match(r"\$([A-Za-z_]\w*|[0-9@*?#])",raw[index:])
                if match: output.append(self.variable(match[1])); index+=len(match[0]); continue
            output.append(char); index+=1
        value="".join(output)
        values=[value] if protected else value.split()
        if not protected and glob:
            expanded=[]
            for value in values:
                if any(ch in value for ch in '*?['):
                    matches=sorted(name for name in self.files.keys()|self.directories if name not in ('.','/tmp')
                                   and len(name.split('/')) == len(value.split('/')) and not posixpath.basename(name).startswith('.') and fnmatch.fnmatchcase(name,value))
                    expanded.extend(matches or [value])
                else: expanded.append(value)
            values=expanded
        return values
    def run(self,node,stdin=None):
        self.tick(); stdin=stdin or _Input(); kind=node[0]
        if kind=="sequence":
            result=Result()
            for child in node[1]:
                result=_merge(result,self.run(child,stdin))
                if result.stop: break
            self.status=result.code; return result
        if kind=="andor":
            result=self.run(node[2],stdin)
            if not result.stop and (node[1]=="&&" and result.code==0 or node[1]=="||" and result.code!=0): result=_merge(result,self.run(node[3],stdin))
            self.status=result.code; return result
        if kind=="not":
            result=self.run(node[1],stdin); result.code=int(result.code==0); self.status=result.code; return result
        if kind=="pipeline":
            result=Result(); data=stdin.remaining()
            for child in node[1]:
                current=self.run(child,_Input(data)); data=current.output
                result=Result(current.output,result.error+current.error,current.code,current.stop)
                if result.stop: break
            self.status=result.code; return result
        if kind=="redirect": return self.redirect(node[1],node[2],stdin)
        if kind=="if":
            condition=self.run(node[1],stdin)
            if condition.stop: return condition
            result=_merge(condition,self.run(node[2] if condition.code==0 else node[3],stdin)); self.status=result.code; return result
        if kind=="for":
            values=[v for raw in node[2] for v in self.expand(raw)]; result=Result()
            for value in values:
                self.tick(); self.vars[node[1]]=value; result=_merge(result,self.run(node[3],stdin))
                if result.stop: break
            self.status=result.code; return result
        if kind=="while":
            result=Result()
            while True:
                self.tick(); condition=self.run(node[1],stdin)
                result.output+=condition.output; result.error+=condition.error
                if condition.stop: return _merge(result,condition)
                if condition.code!=0: break
                result=_merge(result,self.run(node[2],stdin))
                if result.stop: break
            self.status=result.code; return result
        if kind=="simple":
            raw,redirs=[],[]; index=0
            while index<len(node[1]):
                word=node[1][index]
                if word in ('<','>','>>','1>','2>','2>>','>&','1>&','2>&'):
                    if index+1>=len(node[1]): raise UnsupportedScript("リダイレクト先がありません。")
                    redirs.append((word,node[1][index+1])); index+=2
                else: raw.append(word); index+=1
            if redirs: return self.redirect(('simple',raw),redirs,stdin)
            result=self.simple(raw,stdin); self.status=result.code; return result
        raise UnsupportedScript("この構文には対応していません。")
    def redirect(self,node,redirs,stdin):
        targets=[]
        for op,raw in redirs:
            values=self.expand(raw,glob=False)
            if len(values)!=1: return Result(error="ambiguous redirect\n",code=1)
            name=values[0]
            if op=='<':
                path=self.path(name)
                if path not in self.files: return Result(error=f"{name}: No such file or directory\n",code=1)
                stdin=_Input(self.files[path])
            elif op in ('>','>>','1>','2>','2>>'):
                path=self.path(name)
                if op in ('>','1>','2>'): self.files[path]=''
                targets.append((op,path))
            elif name not in ('1','2'): raise UnsupportedScript("ファイル記述子の転送は1と2だけに対応しています。")
            else: targets.append((op,name))
        result=self.run(node,stdin)
        for op,name in targets:
            if op in ('>','>>','1>'): self.files[name]=self.files.get(name,'')+result.output; result.output=''
            elif op in ('2>','2>>'): self.files[name]=self.files.get(name,'')+result.error; result.error=''
            elif op in ('>&','1>&') and name=='2': result.error+=result.output; result.output=''
            elif op=='2>&' and name=='1': result.output+=result.error; result.error=''
        return result
    def test(self,args):
        if not args: return False
        if args[0]=='!': return not self.test(args[1:])
        for op in ('-o','||','-a','&&'):
            if op in args:
                index=args.index(op); left,right=self.test(args[:index]),self.test(args[index+1:])
                return left or right if op in ('-o','||') else left and right
        if len(args)==1: return bool(args[0])
        if len(args)==2:
            op,value=args; path=self.path(value)
            if op=='-f': return path in self.files
            if op=='-d': return path in self.directories
            if op=='-s': return bool(self.files.get(path,''))
            if op=='-e': return path in self.files or path in self.directories
            if op=='-z': return not value
            if op=='-n': return bool(value)
        if len(args)==3:
            left,op,right=args
            if op in ('=','=='): return left==right
            if op=='!=': return left!=right
            try:
                a,b=int(left),int(right)
                comparisons={'-eq':a==b,'-ne':a!=b,'-gt':a>b,'-ge':a>=b,'-lt':a<b,'-le':a<=b}
                if op in comparisons: return comparisons[op]
            except ValueError: return False
        raise UnsupportedScript("この test 条件には対応していません。")
    def simple(self,raw,stdin):
        assignments={}; self.substitution_status=None
        while raw and re.match(r'^[A-Za-z_]\w*=',raw[0]):
            name,expression=raw.pop(0).split('=',1)
            values=self.expand(expression,glob=False); assignments[name]=' '.join(values)
        if not raw:
            self.vars.update(assignments); return Result(code=self.substitution_status or 0)
        previous={key:self.vars.get(key) for key in assignments}; self.vars.update(assignments)
        try:
            words=[value for word in raw for value in self.expand(word)]
            if not words: return Result()
            command,args=words[0],words[1:]
            if command in ('true',':'): return Result()
            if command=='false': return Result(code=1)
            if command=='exit': return Result(code=int(args[0]) if args else self.status,stop=True)
            if command in ('test','[','[['):
                if command in ('[','[['):
                    end=']' if command=='[' else ']]'
                    if args[-1:]!=[end]: return Result(error='test: closing bracket missing\n',code=2)
                    args=args[:-1]
                return Result(code=0 if self.test(args) else 1)
            if command=='echo':
                newline=True
                if args[:1]==['-n']: newline=False; args=args[1:]
                if args[:1] in (['-e'],['-E']): raise UnsupportedScript("echo のエスケープ指定は未対応です。printf を使えます。")
                return Result(' '.join(args)+('\n' if newline else ''))
            if command=='printf': return self.printf(args)
            if command=='set':
                if args in (['-u'],['-o','nounset']): self.nounset=True
                elif args in (['+u'],['+o','nounset']): self.nounset=False
                else: raise UnsupportedScript("この評価器の set は -u / +u と nounset に対応しています。")
                return Result()
            if command=='read':
                preserve=assignments.get('IFS',self.vars.get('IFS'))==''; raw_mode='-r' in args
                names=[arg for arg in args if not arg.startswith('-')] or ['REPLY']
                if len(names)!=1: raise UnsupportedScript("read は1変数への行読み取りに対応しています。")
                line,ended=stdin.read()
                if line is None: return Result(code=1)
                if not raw_mode: line=re.sub(r'\\(.)',r'\1',line)
                self.vars[names[0]]=line if preserve else line.strip()
                return Result(code=0 if ended else 1)
            if command=='cat':
                output=''
                for name in args:
                    if self.path(name) not in self.files: return Result(error=f'cat: {name}: No such file or directory\n',code=1)
                    output+=self.files[self.path(name)]
                return Result(output if args else stdin.remaining())
            if command=='grep':
                flags=set(); rest=[]
                for arg in args:
                    if arg.startswith('-') and arg!='-':
                        if not set(arg[1:])<=set('qinv'): raise UnsupportedScript("grep は -q/-i/-n/-v に対応しています。")
                        flags.update(arg[1:])
                    else: rest.append(arg)
                if not rest: return Result(code=2)
                pattern,*names=rest; text=stdin.remaining()
                if names:
                    if any(self.path(name) not in self.files for name in names):
                        missing=next(name for name in names if self.path(name) not in self.files)
                        return Result(error=f'grep: {missing}: No such file or directory\n',code=2)
                    text=''.join(self.files[self.path(name)] for name in names)
                try: regex=re.compile(pattern,re.I if 'i' in flags else 0)
                except re.error: return Result(error='grep: invalid pattern\n',code=2)
                lines=[(i,line) for i,line in enumerate(text.splitlines(),1) if bool(regex.search(line))!=('v' in flags)]
                output='' if 'q' in flags else ''.join((str(i)+':' if 'n' in flags else '')+line+'\n' for i,line in lines)
                return Result(output,code=0 if lines else 1)
            if command=='mktemp':
                if self.mktemp_fails: return Result(error='mktemp: failed to create file\n',code=1)
                self.temp_count+=1; name=f'/tmp/dojo-script-{self.temp_count}'; self.files[name]=''; return Result(name+'\n')
            if command=='rm':
                for name in args:
                    if name.startswith('-') or name=='--': continue
                    self.files.pop(self.path(name),None)
                return Result()
            if command=='trap':
                if len(args)!=2 or args[1] not in ('EXIT','0'): raise UnsupportedScript("trap は EXIT 時の処理に対応しています。")
                self.trap=args[0]; return Result()
            if command=='wc':
                if args!=['-l']: raise UnsupportedScript("スクリプト中の wc は標準入力の -l に対応しています。")
                return Result(str(stdin.remaining().count('\n'))+'\n')
            raise UnsupportedScript(f"この評価器で未対応のコマンドです: {command}")
        finally:
            for key,value in previous.items():
                if value is None: self.vars.pop(key,None)
                else: self.vars[key]=value
    def printf(self,args):
        if not args: return Result()
        format_string,*values=args
        format_string=re.sub(r'\\([ntr\\])',lambda m:{'n':'\n','t':'\t','r':'\r','\\':'\\'}[m[1]],format_string)
        output=[]; index=0; first=True
        while first or index<len(values):
            first=False; used=0; position=0
            while position<len(format_string):
                char=format_string[position]
                if char!='%': output.append(char); position+=1; continue
                position+=1
                if position>=len(format_string): raise UnsupportedScript("printf の書式の末尾を確認してください。")
                spec=format_string[position]; position+=1
                if spec=='%': output.append('%'); continue
                if spec not in ('s','d'): raise UnsupportedScript("printf は %s / %d / %% に対応しています。")
                value=values[index] if index<len(values) else ''
                index+=1; used+=1
                try: output.append(str(int(value or '0')) if spec=='d' else value)
                except ValueError: return Result(error='printf: invalid number\n',code=1)
            if not used: break
            if len(''.join(output))>65536: raise ScriptLimit("出力が大きすぎます。")
        return Result(''.join(output))


def evaluate(source, case=None):
    """Run only in virtual memory and return observable behavior for one input."""
    parser=_Parser(source); program=parser.sequence()
    if parser.peek() is not None: raise UnsupportedScript("スクリプトの末尾を確認してください。")
    shell=_Shell(case or {}); result=shell.run(program)
    if shell.trap is not None:
        status=result.code; shell.status=status
        trap_parser=_Parser(shell.trap); cleanup=shell.run(trap_parser.sequence())
        result=_merge(result,cleanup)
        if not cleanup.stop: result.code=status
    return {'output':result.output,'error':result.error,'code':result.code,'files':shell.files,'nounset':shell.nounset}


@lru_cache(maxsize=128)
def _check_cached(source, specification):
    behavior=json.loads(specification)
    reference=behavior['reference']
    if behavior.get('require_shebang') and not re.match(r'^#!\s*(?:/bin/bash|/usr/bin/env\s+bash)\s*(?:\n|$)', source):
        return False, '先頭行にBash用の shebang（#!/bin/bash など）を書いてください。'
    try:
        for index,case in enumerate(behavior['cases'],1):
            expected=evaluate(reference,case); actual=evaluate(source,case)
            keys=['output','code','files']
            if behavior.get('check_stderr',True): keys.append('error')
            if behavior.get('require_nounset'): keys.append('nounset')
            if any(actual[key]!=expected[key] for key in keys):
                labels={'output':'標準出力','error':'標準エラー','code':'終了コード','files':'ファイルの内容・後片付け','nounset':'未設定変数の検査設定'}
                difference=next(labels[key] for key in keys if actual[key]!=expected[key])
                return False,f'確認ケース{index}で{difference}が要件と異なります。引数や空の入力も確認してください。'
    except UnsupportedScript as error:
        return False,'未対応の構文・操作: '+str(error)
    except (ScriptLimit,RecursionError) as error:
        return False,'評価上限: '+str(error)
    except (ValueError,TypeError,IndexError,KeyError) as error:
        return False,'構文・値を確認してください: '+str(error)
    return True,''


def check_behavior(source, behavior):
    """Compare observable results for every supplied test case, without host access."""
    return _check_cached(source,json.dumps(behavior,sort_keys=True,ensure_ascii=False))
