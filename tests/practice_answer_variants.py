# Copyright (c) 2026 leo0607y
"""代表解とは異なる道具・手順で書いた実践課題の解答例。"""
INDEPENDENT = {
'1-1': '''pwd
ls -A
submit "$(awk '/^合言葉: / { print $2 }' .secret_note)"''',
'1-2': '''cd "$(find warehouse -type f -name treasure.txt -printf '%h')"''',
'1-3': '''submit "$(find logs -maxdepth 1 -type f -printf '%T@ %f\\n' | sort -rn | head -1 | cut -d' ' -f2-)"''',
'1-4': '''python3 - <<'PYCODE'
from pathlib import Path
for folder in ('myapp/src/components','myapp/src/utils','myapp/tests/unit','myapp/docs'):
    Path(folder).mkdir(parents=True,exist_ok=True)
for name in ('myapp/README.md','myapp/src/main.py','myapp/tests/unit/test_main.py'):
    Path(name).write_text('')
PYCODE''',
'1-5': '''mkdir --parents config_backup
tar -C config -cf - . | tar -C config_backup -xf -
install -m 644 nginx.conf nginx.conf.bak''',
'1-6': '''python3 - <<'PYCODE'
from pathlib import Path
import shutil
shutil.rmtree('tmp_cache')
for path in Path('.').glob('*.tmp'):
    if path.is_file(): path.unlink()
PYCODE''',
'1-7': '''sed -n '1,3p' server.log > header.txt
awk '{line[NR]=$0} END {for(i=NR-4;i<=NR;i++) print line[i]}' server.log > last5.txt
submit "$(awk '/最新パスコード/ {sub(/^.*: /, ""); print}' manual.txt)"''',
'1-8': '''mkdir --parents backup/secrets/2025
find messy_project -type f -name '.env*' ! -name .env.example -exec mv -t backup/secrets/2025 -- {} +''',
'2-1': '''./deploy.sh &>> deploy.log
exec 3>/dev/null
./noisy.sh 2>&3 > result.txt''',
'2-2': '''awk 'tolower($0) ~ /error/' app.log > errors.txt
submit "$(awk 'tolower($0) ~ /warn/ {n++} END {print n+0}' app.log)"''',
'2-3': '''python3 - 2>/dev/null <<'PYCODE'
from pathlib import Path
found=[]
for path in Path('src').rglob('*'):
    try:
        if path.is_file() and 'PASSWORD=' in path.read_text(): found.append(str(path))
    except (PermissionError,UnicodeError): pass
Path('leaked.txt').write_text(''.join(p+'\\n' for p in sorted(found)))
PYCODE''',
'2-4': '''awk 'NF && $0 !~ /^[[:space:]]*#/' app.conf > clean.conf''',
'2-5': '''awk '{line[NR]=$0} /OutOfMemoryError/{hit=NR} END {for(i=hit-2;i<=hit+2;i++) print line[i]}' batch.log > context.txt''',
'2-6': '''python3 - <<'PYCODE'
from pathlib import Path
import time
selected=sorted(str(p) for p in Path('project').rglob('*.log') if p.is_file() and p.stat().st_size>1024*1024)
Path('big_logs.txt').write_text(''.join(p+'\\n' for p in selected))
for p in Path('backups').glob('*.tar.gz'):
    if time.time()-p.stat().st_mtime >= 8*86400: p.unlink()
PYCODE''',
'2-7': '''awk '$9==500 {count[$1]++} END {for(ip in count) print count[ip],ip}' access.log | sort -rn > report.txt''',
'2-8': '''python3 - <<'PYCODE'
from pathlib import Path
import csv
with open('users.csv') as stream:
    rows=list(csv.DictReader(stream))
Path('dev_emails.txt').write_text(''.join(row['email']+'\\n' for row in rows if row['department']=='dev'))
p=Path('config.yaml')
p.write_text(p.read_text().replace('db_host: localhost','db_host: db.prod.internal').replace('debug: true','debug: false'))
PYCODE''',
'3-1': '''chmod u=rwx,go=rx deploy.sh
chmod u=rw,go= secret.key
chmod u=rw,go=r index.html
submit "$(umask)"''',
'3-2': '''chmod 744 scripts/*.sh
chmod 664 public/*.txt''',
'3-3': '''python3 - <<'PYCODE'
from pathlib import Path
import os
for link,target in (('current','versions/app-2.1.0'),('logs','logs_store')):
    path=Path(link)
    path.unlink()
    path.symlink_to(target)
os.link('data.txt','data_hard.txt')
PYCODE''',
'3-4': '''export PATH="${PATH}:$(pwd)/mytools/bin"
export APP_ENV=production
hello-lq''',
}
