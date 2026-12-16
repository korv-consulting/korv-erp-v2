#!/usr/bin/env python3
import ast,csv,re,subprocess,sys
from pathlib import Path
from xml.etree import ElementTree as ET
A=Path(__file__).resolve().parents[1]/'custom_addons'
errors=[]; counts={k:0 for k in ('modules','python','xml','csv','javascript','manifest_entries')}
for p in sorted(A.rglob('*.py')):
    counts['python']+=1
    try: ast.parse(p.read_text(encoding='utf-8-sig'),str(p))
    except Exception as e: errors.append(f'{p}: {e}')
for p in sorted(A.rglob('*.xml')):
    counts['xml']+=1
    try: ET.parse(p)
    except Exception as e: errors.append(f'{p}: {e}')
for p in sorted(A.rglob('*.csv')):
    counts['csv']+=1
    try:
        with p.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.reader(f))
        if not rows or any(len(row)!=len(rows[0]) for row in rows): errors.append(f'{p}: inconsistent CSV columns')
    except Exception as e: errors.append(f'{p}: {e}')
for p in sorted(A.rglob('__manifest__.py')):
    counts['modules']+=1
    try:
        d=ast.literal_eval(p.read_text()); files=d.get('data',[])+d.get('demo',[])
        for asset_list in d.get('assets',{}).values():
            for x in asset_list:
                if isinstance(x,str) and x.startswith(p.parent.name+'/'): files.append(x.split('/',1)[1])
        for x in files:
            counts['manifest_entries']+=1
            if not (p.parent/x).exists(): errors.append(f'{p}: missing {x}')
    except Exception as e: errors.append(f'{p}: {e}')
import shutil
if shutil.which('node'):
    for p in sorted(A.rglob('*.js')):
        counts['javascript']+=1
        result=subprocess.run(['node','--input-type=module','--check'],input=p.read_text(),text=True,capture_output=True)
        if result.returncode: errors.append(f'{p}: {result.stderr}')
else: print('Node absent — JS non vérifié')
for key,value in counts.items(): print(key, value)
for err in errors: print('ERROR:',err)
print('PASS' if not errors else 'FAIL')
sys.exit(bool(errors))
