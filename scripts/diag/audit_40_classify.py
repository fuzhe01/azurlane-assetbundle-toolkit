"""未解析 40 个的最终分类：分清「代码问题」与「数据缺口」。

## 分类
A. 模板有名字但没取到  ⇒ 代码问题，要修
B. 模板确实没名字      ⇒ 数据缺口，保持「皮肤N」是正确行为
C. 占位符展开失败      ⇒ 代码问题，要修
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
tpl = json.load(io.open(os.path.join(ROOT, 'inputs', 'azdata',
                                     'ship_skin_template.json'), encoding='utf-8'))
npc = {}
try:
    npc = json.load(io.open(os.path.join(ROOT, 'inputs', 'gamecfg',
                                         'npc_painting_name.json'), encoding='utf-8'))
except Exception:
    pass

byp = {}
for k, v in tpl.items():
    if isinstance(v, dict) and v.get('painting'):
        byp.setdefault(str(v['painting']), v)

ART_ONLY = {'n', 'hx'}
SRC = {'wjz', 'doa', 'ex', 'tolove', 'ger'}


def cands(stem):
    out = [stem]
    t = stem.split('_')
    while len(t) > 1 and t[-1] in ART_ONLY:
        t.pop()
    out.append('_'.join(t))
    t2 = list(t)
    while len(t2) > 1 and t2[-1] in SRC:
        t2.pop()
    out.append('_'.join(t2))
    t3 = list(t2)
    while len(t3) > 1 and re.fullmatch(r'\d+', t3[-1]):
        t3.pop()
    out.append('_'.join(t3))
    return out


rows = []
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        lb = str(sk.get('label') or '')
        if re.match(r'^皮肤\d*', lb) or not lb:
            rows.append((s.get('name'), str(sk.get('key')), lb))

A, B, C = [], [], []
for nm, k, lb in rows:
    hit = None
    for c in cands(k):
        v = byp.get(c) or byp.get(c.lower())
        if v and v.get('name'):
            hit = (c, v.get('name'))
            break
    if hit:
        A.append((nm, k, lb, hit))
    elif k in npc:
        # 秘书舰族：npc_painting_name 有 cn，但那是**角色名**不是皮肤名
        B.append((nm, k, lb, 'npc_painting_name 只有角色名'))
    else:
        # 看模板里有没有这行（可能 name 为空）
        hasrow = any(c in byp for c in cands(k))
        if hasrow:
            C.append((nm, k, lb, '模板有行但 name 空/占位'))
        else:
            B.append((nm, k, lb, '模板无此行'))

print(f'未解析 {len(rows)}')
print(f'  A. 模板有名字但没取到（代码问题）: {len(A)}')
print(f'  B. 模板确实没名字（数据缺口）    : {len(B)}')
print(f'  C. 模板有行但 name 空（待查）    : {len(C)}')
print()
for tag, arr in (('A 代码问题', A), ('C 待查', C)):
    if arr:
        print(f'=== {tag} ===')
        for nm, k, lb, hit in arr:
            print(f'  {str(nm):14s} {k:28s} {lb:18s} → {hit}')
        print()
print('=== B（数据缺口，保持「皮肤N」是对的）===')
for nm, k, lb, why in B:
    print(f'  {str(nm):14s} {k:28s} {lb:18s} {why}')