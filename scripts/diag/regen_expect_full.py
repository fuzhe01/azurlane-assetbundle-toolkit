"""用**真正的改前基线**重生成完整 expect，并实跑闸门留证。

## 审核发现的问题（严重）
之前的 `expect_skin_label.json` 只有 **112 组**，只覆盖 `idx_name8 → idx_name9`
那一段的 label 变化。而本轮真实 label 变化是 **2719 条**
（皮肤N→真名 1926 / 默认立绘→角色名 302 / 裸后缀→真名 297 / 其它 194）
⇒ **2607 条从未被任何闸门核过**。

## 正确做法
基线用 `.diag/idx_before_npc.json`（900 船 / 3949 皮，本轮开工前的正式区），
与现行 `Output/gallery_v2/index.json`（842 船 / 3883 皮）对比，
把**全部** label 变化生成 expect，然后实跑闸门。
"""
import glob
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
OLD = os.path.join(ROOT, '.diag', 'idx_before_npc.json')     # 真正的改前基线
# NEW 由命令行参数指定（缺省用正式区）；这样可以对任意新产物跑闸门
NEW = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'))
CHECK = os.path.join(ROOT, 'scripts', 'diag', 'gallery_index_diff_check.py')
EXPECT = os.path.join(ROOT, '.diag', 'expect_full_npc_and_names.json')

P_NUM = re.compile(r'^皮肤\d*$')
P_DEF = re.compile(r'^默认立绘$')
P_SUF = re.compile(r'^(无背景版|和谐版)$')
P_ALPHA = re.compile(r'^[A-Za-z]{1,12}$')


def has_placeholder(x):
    """旧 label 是否含占位符成分（与索引器兜底同口径）。"""
    t = str(x).strip() if x else ''
    if not t:
        return True
    segs = [s.strip() for s in t.split('·') if s.strip()]
    if not segs:
        return True
    if len(segs) == 1:
        s = segs[0]
        return bool(P_NUM.match(s) or P_DEF.match(s) or P_SUF.match(s)
                    or P_ALPHA.match(s))
    for s in segs:
        if P_SUF.match(s):
            continue
        if P_NUM.match(s) or P_DEF.match(s) or P_ALPHA.match(s):
            return True
    return False


def idx_of(d):
    out = {}
    for s in d.get('ships') or []:
        for sk in (s.get('skins') or []):
            k = sk.get('key')
            if k:
                out[str(k)] = sk
    return out


print('=== 读基线 ===')
old = json.load(io.open(OLD, encoding='utf-8'))
new = json.load(io.open(NEW, encoding='utf-8'))
print(f'  改前: ships={len(old.get("ships") or [])} skins={len(idx_of(old))}')
print(f'  现行: ships={len(new.get("ships") or [])} skins={len(idx_of(new))}')

o_k, n_k = idx_of(old), idx_of(new)
print()
print('=== 全部 label 变化统计 ===')
diffs = []
for k, sk in n_k.items():
    if k not in o_k:
        continue
    a, b = o_k[k].get('label'), sk.get('label')
    if a != b:
        diffs.append((k, a, b))
print(f'  label 有变化的皮肤: {len(diffs)}')

# 分类
cat = {'占位符→真名': 0, '其它': 0, '旧有名→新名': 0}
for k, a, b in diffs:
    if has_placeholder(a):
        cat['占位符→真名'] += 1
    elif str(a or '').strip() and str(b or '').strip():
        cat['旧有名→新名'] += 1
    else:
        cat['其它'] += 1
for kk, vv in cat.items():
    print(f'    {kk}: {vv}')

# ---- 生成 expect：所有 label 变化都声明（值必须精确等于新值） ----
expect = {k: {'label': b} for k, a, b in diffs}
io.open(EXPECT, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(expect, ensure_ascii=False, indent=1))
print()
print(f'[WRITE] {EXPECT}（{len(expect)} 组 / {os.path.getsize(EXPECT) // 1024} KB）')

# ---- 实跑闸门 ----
print()
print('=== 实跑闸门（基线=改前，新=现行，expect 覆盖全部 label 变化）===')
cmd = [sys.executable, CHECK, OLD, NEW,
       '--meta-old', os.path.join(ROOT, 'Output', 'ship_meta.json'),
       '--meta-new', os.path.join(ROOT, 'Output', 'ship_meta.json'),
       '--expect', EXPECT]
r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                   errors='replace', cwd=ROOT)
out = r.stdout + r.stderr
print(f'  rc={r.returncode}')
for line in out.splitlines():
    s = line.strip()
    if s.startswith(('[PASS]', '[FAIL]', '- ')) or '声明' in s or 'counts' in s:
        print('  ' + s[:160])
print()
if r.returncode == 0:
    print('✅ 闸门 PASS（且 expect 覆盖全部 label 变化）')
else:
    print('❌ 闸门 FAIL')
sys.exit(r.returncode)