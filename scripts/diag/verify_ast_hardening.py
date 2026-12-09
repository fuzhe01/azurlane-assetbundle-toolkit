"""AST 版的 9 种攻击变体 + 4 种误杀变体验证（DoD 6.5 双向）。

## 判据
```
9 种攻击变体：全部 MISS（build_bg_meta.py 不在 called 里）
4 种误杀变体：called 数不变（不吞真代码）
```
"""
import io
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
UP = os.path.join(ROOT, 'scripts', 'update_pipeline.py')
BAK = os.path.join(ROOT, '.diag', '_up_attack_bak.py')

TARGET = 'build_bg_meta.py'

ATTACKS = [
    ('V1 行首注释', '# AUDIT: (\'%s\', \'prod.json\', 10000) x'),
    ('V2 行尾注释', '_X = 1  # (\'%s\', \'prod.json\', 10000)'),
    ('V3 普通字符串', '_S = "(\'%s\', \'prod.json\', 10000)"'),
    ('V4 log 文案', 'log("(\'%s\', \'prod.json\', 10000)")'),
    ('V5 单行 docstring', '"""(\'%s\', \'prod.json\', 10000)"""'),
    ('V6 块 docstring', '"""\n(\'%s\', \'prod.json\', 10000)\n"""'),
    ('V7 隐式拼接字符串', '_T = ("(\'%s\'," \' \' "\'prod.json\', 10000)")'),
    ('V8 真实元组但不在 STEPS', '_AUDIT_STEPS = [(\'%s\', \'prod.json\', 10000)]'),
    ('V9 注释里包 docstring 标记', '# """\n_X = 1\n# """'),
]

MUTATIONS = [
    ('M1 单引号包三引号', "_Q = '\"\"\"'"),
    ('M2 一行两个三引号', '_R = """a""" + """b"""'),
    ('M3 注释行含三引号', '# """'),
    ('M4 行尾注释含三引号', 'x_audit = 1  # """'),
]


def baseline():
    shutil.copy2(UP, BAK)
    r = subprocess.run([sys.executable, '-c',
                        'import sys;sys.path.insert(0,"scripts");'
                        'import verify_pipeline_sync as v;'
                        'c,_=v._pipeline_call_sites();'
                        'print(len(c));print("%s" in c)' % TARGET],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (r.stdout or '').strip().split('\n')
    return int(out[0]), out[1].strip() == 'True'


def try_add(line):
    shutil.copy2(BAK, UP)
    io.open(UP, 'a', encoding='utf-8', newline='\n').write('\n' + line + '\n')
    r = subprocess.run([sys.executable, '-c',
                        'import sys;sys.path.insert(0,"scripts");'
                        'import verify_pipeline_sync as v;'
                        'c,_=v._pipeline_call_sites();'
                        'print(len(c));print("%s" in c)' % TARGET],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (r.stdout or '').strip().split('\n')
    if len(out) < 2 or not out[0].isdigit():
        return None, None, (r.stderr or '')[:120]
    return int(out[0]), out[1].strip() == 'True', None


n0, hit0 = baseline()
print('基线: called=%d, 含 %s = %s' % (n0, TARGET, hit0))
print()

print('=== 9 种攻击变体（全部应 MISS，即 含=%s）===' % False)
att_pass = 0
for name, tpl in ATTACKS:
    line = tpl % TARGET if '%s' in tpl else tpl
    n, hit, err = try_add(line)
    if err:
        print('  %-28s ERR %s' % (name, err))
        continue
    good = (hit is False)
    att_pass += 1 if good else 0
    print('  %-28s called=%d 含=%s  %s' % (name, n, hit, '✅' if good else '🔴 仍被骗'))
print('  攻击挡住: %d/%d' % (att_pass, len(ATTACKS)))

print()
print('=== 4 种误杀变体（called 数应不变）===')
mut_pass = 0
for name, line in MUTATIONS:
    n, hit, err = try_add(line)
    if err:
        print('  %-28s ERR %s' % (name, err))
        continue
    good = (n == n0)
    mut_pass += 1 if good else 0
    print('  %-28s called=%d（基线 %d）  %s' % (name, n, n0, '✅' if good else '🔴 真代码被吞'))
print('  无误杀: %d/%d' % (mut_pass, len(MUTATIONS)))

# 恢复
shutil.copy2(BAK, UP)
os.remove(BAK)
print()
print('已恢复 update_pipeline.py')
n1, hit1 = baseline()
print('恢复后: called=%d, 含=%s' % (n1, hit1))

ok = (att_pass == len(ATTACKS)) and (mut_pass == len(MUTATIONS)) and n1 == n0
print()
print('总判定: %s' % ('PASS（9/9 攻击挡住 + 4/4 无误杀）' if ok else 'FAIL'))
sys.exit(0 if ok else 1)