"""抽查皮肤名是否错配（跨舰/张冠李戴）。

## 判据
皮肤名来自 `ship_skin_template.json` 的 `painting → name`。
若索引器取的 `_cand` 与 skin 的真实 painting 不同，就会把别人的名字安上来。

## 本脚本
抽 20 个「占位符→真名」的样本，逐个：
1. 反查模板里该 skin 的真实 painting 行
2. 对比索引里的 label 是否等于该行的 name
3. 检查名字里有没有**别的舰名**（跨舰错配的典型特征）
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

byp = {}
for k, v in tpl.items():
    if isinstance(v, dict) and v.get('painting'):
        byp.setdefault(str(v['painting']), v)

# 收集所有舰名（用于检测跨舰错配）
ship_names = set()
for s in idx.get('ships') or []:
    n = str(s.get('name') or '')
    if n and len(n) >= 2 and not n.lower().startswith('npc'):
        ship_names.add(n)

# 抽 20 个有真名的皮肤
samples = []
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        lb = str(sk.get('label') or '')
        k = str(sk.get('key') or '')
        if not lb or re.match(r'^皮肤\d*', lb) or lb in ('默认立绘',):
            continue
        base = re.sub(r'·.*$', '', lb)
        samples.append((str(s.get('name')), k, lb, base))
        if len(samples) >= 200:
            break
    if len(samples) >= 200:
        break

import random
random.seed(11)
pick = random.sample(samples, min(20, len(samples)))

print(f'{"舰名":12s} {"skin key":26s} {"label":22s} 模板核对 / 跨舰检测')
print('-' * 100)
issues = []
for sn, k, lb, base in pick:
    # 反查模板
    cands = [k, re.sub(r'_n$', '', k), re.sub(r'_(doa|tolove|ger|wjz)$', '', re.sub(r'_n$', '', k))]
    hit = None
    for c in cands:
        v = byp.get(c) or byp.get(c.lower())
        if v and v.get('name'):
            hit = (c, v.get('name'))
            break
    # 跨舰检测：名字里含**别的**完整舰名
    other = [x for x in ship_names
             if x != sn and len(x) >= 2 and x in base]
    tpl_ok = '—'
    if hit:
        # 模板名去掉 namecode 后比对
        tn = re.sub(r'\{namecode:\d+\}', '', str(hit[1]))
        tpl_ok = '同' if base.replace('_', '') in tn.replace('_', '') or \
                        tn.replace('_', '').startswith(base.replace('_', '')) else f'异({hit[1]!r})'
    cross = f'⚠️ 含其它舰名 {other[:2]}' if other else 'ok'
    if cross.startswith('⚠️'):
        issues.append((sn, k, lb, other))
    print(f'{sn:12s} {k:26s} {lb:22s} {tpl_ok:24s} {cross}')

print()
print(f'=== 跨舰错配嫌疑: {len(issues)} ===')
for i in issues:
    print(f'  {i}')
if not issues:
    print('  ✅ 无跨舰错配')