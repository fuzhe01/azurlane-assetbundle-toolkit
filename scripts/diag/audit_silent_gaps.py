"""系统排查：还有哪些「数据层有、运行时不生效」的遗漏。

## 为什么会漏掉电视换台（根因分析）
电视换台的失效机制是：`_writeDefaults` 每帧把非曲线驱动的参数写回默认值
⇒ `touch_drag26/27` 永远停在 0 ⇒ 累计值到不了 5、画面永远停在 1。
**它不报错、不抛异常、页面看起来完全正常**（电视就是亮着、只是不换台）。
⇒ 这类「静默失效」靠肉眼只能碰运气发现。

本脚本按同一模式系统扫：**真源/数据层声明了某行为，但运行时代码里没有对应处理**。

判据模板：
A. 数据层有该字段/配置，运行时代码里零消费
B. 数据层有 N 条，运行时只处理了 M 条（M < N 且无解释）
C. 有出口定义了但零调用点
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(HTML, encoding='utf-8').read()

print('=== C 类：定义了但零调用点的出口 ===')
# 找 window.__l2Xxx = 定义，然后数调用
defs = re.findall(r'window\.(__l2[A-Za-z0-9_]+)\s*=', src)
from collections import Counter
cc = Counter(defs)
zero = []
for name in sorted(set(defs)):
    # 调用形态：window.name( 或 直接 name(
    n_call = len(re.findall(r'window\.' + re.escape(name) + r'\s*\(', src))
    n_call += len(re.findall(r'(?<![.\w])' + re.escape(name) + r'\s*\(', src))
    n_call -= cc[name]      # 减去定义处
    if n_call <= 0:
        zero.append(name)
print(f'  导出总数 {len(set(defs))}，其中疑似零调用 {len(zero)}:')
for n in zero[:20]:
    print(f'    {n}')

print()
print('=== A 类：数据层有、运行时零消费的字段 ===')
# 拿 index.json 里出现过的 skin/ship 字段，扫页面有没有消费
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
field_use = Counter()
for s in idx['ships'][:50]:
    for k in s:
        field_use['ship.' + k] += 1
    for sk in (s.get('skins') or [])[:5]:
        for k in sk:
            field_use['skin.' + k] += 1

unused = []
for f in sorted(field_use):
    name = f.split('.', 1)[1]
    if name in ('key', 'label', 'image', 'skins', 'spineSkins', 'live2dSkins',
                'id', 'name', 'hasCn', 'npc', 'type', 'rarity', 'faction',
                'category', 'voiceCount', 'spine', 'live2d', 'live2dBase'):
        continue
    # 扫页面里有没有 sk.<name> / ship.<name> / .<name>
    hits = len(re.findall(r'\.' + re.escape(name) + r'\b', src))
    if hits == 0:
        unused.append(f)
print(f'  索引里出现、页面零引用的字段: {len(unused)}')
for f in unused[:25]:
    print(f'    {f}')

print()
print('=== B 类：数据层条数 vs 运行时处理条数 ===')
# listener_data 行数
l2d_src = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
d = json.load(io.open(l2d_src, encoding='utf-8'))
has_listener = sum(1 for v in d.values()
                   if isinstance(v, dict) and (v.get('listener_data') or {}).get('change'))
has_trigger = sum(1 for v in d.values()
                  if isinstance(v, dict) and v.get('action_trigger'))
has_revert = sum(1 for v in d.values()
                 if isinstance(v, dict) and v.get('revert_idle_index'))
print(f'  ship_l2d.json 总行 {len(d)}')
print(f'    有 listener_data.change : {has_listener}')
print(f'    有 action_trigger       : {has_trigger}')
print(f'    有 revert_idle_index    : {has_revert}')
for feat, pat in (('listener', r'_listenerApplyFor'),
                  ('action_trigger', r'__l2ActionFor'),
                  ('revert', r'revert_idle_index')):
    print(f'    页面提到 {feat}: {len(re.findall(pat, src))} 次')
