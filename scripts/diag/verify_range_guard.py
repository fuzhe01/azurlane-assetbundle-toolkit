"""区间保护 + 越界检测的双向验证（DoD 6.5）。

## 判据
```
阳性（应报）：改长区间尾部行（L202 / L1270）⇒ 报 CONTENT_DRIFT
阴性（应报）：规格书写 :100-9000（越界）⇒ 报 OUT_OF_RANGE
基线（不应报）：不改任何东西 ⇒ 全部有效
```
"""
import io
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN'
SPEC = os.path.join(ROOT, 'docs', 'LIVE2D_MECHANISM_SPEC.md')
SPEC_BAK = os.path.join(ROOT, '.diag', '_spec_rng_bak.md')

CASES = [
    ('长区间尾部 L202（live2ddrag.lua:121-203 内）',
     'view/ship/live2ddrag.lua', 202, True),
    ('长区间尾部 L1270（live2dpainting.lua:1199-1277 内）',
     'view/ship/live2dpainting.lua', 1270, True),
    ('短区间内部 L650（live2ddrag.lua:631-665 内）',
     'view/ship/live2ddrag.lua', 650, True),
    ('区间端点 L665（live2ddrag.lua:631-665 终点）',
     'view/ship/live2ddrag.lua', 665, True),
]


def run_spec():
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'verify_spec_refs.py')],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = r.stdout or ''
    drift = sum(1 for l in out.split('\n') if '内容漂移' in l or '现在:' in l)
    oob = sum(1 for l in out.split('\n') if 'OUT_OF_RANGE' in l)
    return r.returncode, drift, oob, out


print('=== 基线 ===')
rc0, d0, o0, _ = run_spec()
print('rc=%d 漂移=%d 越界=%d' % (rc0, d0, o0))

print()
print('=== 阳性：改区间内某行，应报漂移 ===')
pos_ok = 0
for name, rel, ln, expect in CASES:
    p = os.path.join(LUA, rel.replace('/', os.sep))
    bak = p + '.rng2'
    shutil.copy2(p, bak)
    try:
        lines = io.open(p, encoding='utf-8').read().split('\n')
        if ln - 1 >= len(lines):
            print('  %-46s 行号越界（文件 %d 行）' % (name, len(lines)))
            continue
        lines[ln - 1] = 'local __RANGE2_MUTATION_%d__ = 1' % ln
        io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
        rc, drift, oob, out = run_spec()
        got = (rc != 0 and drift > 0)
        pos_ok += 1 if got else 0
        print('  %-46s rc=%d 漂移=%d  %s' % (name, rc, drift, '✅' if got else '🔴 未报'))
    finally:
        shutil.move(bak, p)

print()
print('=== 阴性：规格书写越界区间，应报 OUT_OF_RANGE ===')
shutil.copy2(SPEC, SPEC_BAK)
try:
    txt = io.open(SPEC, encoding='utf-8', errors='replace').read()
    # 追加一行越界引用
    txt2 = txt + '\n\n<!-- AUDIT: live2ddrag.lua:100-9000 越界测试 -->\n'
    io.open(SPEC, 'w', encoding='utf-8', newline='\n').write(txt2)
    rc, drift, oob, out = run_spec()
    good = (rc != 0 and oob > 0)
    print('  rc=%d OUT_OF_RANGE=%d  %s' % (rc, oob, '✅ 报出' if good else '🔴 静默通过'))
finally:
    shutil.move(SPEC_BAK, SPEC)

print()
rc1, d1, o1, _ = run_spec()
print('恢复后: rc=%d 漂移=%d 越界=%d' % (rc1, d1, o1))

ok = (pos_ok == len(CASES)) and good and (rc1 == rc0)
print()
print('总判定: %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)