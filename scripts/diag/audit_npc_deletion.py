"""核实 npc 删除是否删对了（不靠脚本自证，直接查盘上文件）。"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))
tpl = json.load(io.open(os.path.join(ROOT, 'inputs', 'azdata',
                                     'ship_skin_template.json'), encoding='utf-8'))

# 盘上所有主立绘 stem
paint = set()
for f in os.listdir(PV):
    if f.endswith('.png') and not re.search(r'_face\d+$', f[:-4]):
        paint.add(f[:-4])

# index 里所有皮肤 key
n_k = set()
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        if sk.get('key'):
            n_k.add(str(sk['key']))
var_k = {str(v.get('key')) for v in (idx.get('variants') or []) if v.get('key')}
sil_k = {str(v.get('key')) for v in (idx.get('silhouettes') or []) if v.get('key')}

byp = {}
for k, v in tpl.items():
    if isinstance(v, dict) and v.get('painting'):
        byp.setdefault(str(v['painting']), v)

print(f'盘上主立绘 {len(paint)} / index skins {len(n_k)} / variants {len(var_k)} / silhouettes {len(sil_k)}')
print()

ART_ONLY = {'n', 'hx'}
SRC = {'wjz', 'doa', 'ex', 'tolove', 'ger'}


def no_npc(k):
    return re.sub(r'^npc', '', k, flags=re.I)


def strip_n(k):
    return re.sub(r'_n$', '', k)


npcs = sorted(k for k in paint if k.lower().startswith('npc'))
print(f'=== 盘上 npc* 立绘 {len(npcs)} 个，逐个核实「去前缀后本体真有」===')
print(f'{"npc stem":34s} {"去前缀":30s} 盘上有? index有? variants? 模板?')
print('-' * 100)
bad = []
for k in npcs:
    s1 = no_npc(k)
    s2 = strip_n(s1)
    on_paint = (s1 in paint) or (s2 in paint)
    in_idx = (s1 in n_k) or (s2 in n_k)
    in_var = (s1 in var_k) or (s2 in var_k)
    in_tpl = (s1 in byp) or (s2 in byp) or (s1.lower() in byp) or (s2.lower() in byp)
    ok = on_paint or in_idx or in_var or in_tpl
    if not ok:
        bad.append(k)
    mark = '✅' if ok else '❌ 无对应'
    print(f'{k:34s} {s1:30s} {str(on_paint):8s} {str(in_idx):8s} {str(in_var):9s} {str(in_tpl):5s} {mark}')

print()
if bad:
    print(f'❌ 有 {len(bad)} 个 npc 立绘去前缀后**四路全无对应**，可能是误删：')
    for b in bad:
        print(f'  {b}')
else:
    print(f'✅ 全部 {len(npcs)} 个 npc 立绘去前缀后都有对应 ⇒ 删除正确')

print()
print('=== 反向核实：index 里还有 npc 吗 ===')
left = sorted(k for k in n_k if k.lower().startswith('npc'))
print(f'  skins 里 npc*: {len(left)}  {left[:5]}')
left2 = sorted(k for k in var_k if k.lower().startswith('npc'))
print(f'  variants 里 npc*: {len(left2)}  {left2[:5]}')