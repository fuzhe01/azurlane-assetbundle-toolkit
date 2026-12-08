"""核实审核给的关键线索：这 5 格静态绑定 Param28（中文名「切换」）。

## 审核的说法（audit-deadres2 的 B3）
```
band 285 -> slot [381] -> keyform_binding_index[381] = 686
binding 686 keys = [0.0, 1.0]
owner: param[382] = Param28  min=0 max=1 default=0
```
运行时 `Param28` 设 0..1 全部无效（0 个 drawable 变化）。

## 本脚本核实
1. Param28 的官方中文名是什么？
2. Param28 在 ship_l2d_map 里是什么角色（有没有 listener）？
3. 运行时写 Param28 时，那 5 格的 **vis / opacity / 顶点** 有没有任何变化？
4. Param28 和 touch_drag27 有没有任何数据层关联？
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GV = os.path.join(ROOT, 'Output', 'gallery_v2')
KEY = 'feiteliekaer_4'


def load(p):
    try:
        return json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return None


print('=== 1. Param28 的官方中文名 ===')
meta = (load(os.path.join(GV, 'l2d_runtime_meta.json')) or {}).get(KEY) or {}
params = meta.get('params') or {}
for p in ('Param28', 'Param15', 'Param68', 'touch_drag27'):
    print(f'  {p:14s} {params.get(p)!r}')

print()
print('=== 2. Param28 在 ship_l2d_map 里的角色 ===')
sm = load(os.path.join(GV, 'ship_l2d_map.json')) or {}
rows = sm.get(KEY)
if isinstance(rows, dict):
    rows = rows.get('rows') or rows.get('entries') or []
hit = [r for r in (rows or []) if isinstance(r, dict)
       and str(r.get('param')) == 'Param28']
print(f'  命中 {len(hit)} 行')
for h in hit:
    print(f'    {json.dumps(h, ensure_ascii=False)[:280]}')

print()
print('=== 3. touch_drag27 那行（对照）===')
hit2 = [r for r in (rows or []) if isinstance(r, dict)
        and str(r.get('param')) == 'touch_drag27']
for h in hit2:
    print(f'    {json.dumps(h, ensure_ascii=False)[:300]}')

print()
print('=== 4. 数据层里 Param28 与 touch_drag27 有无关联 ===')
sl = load(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')) or {}
n28 = 0
n27 = 0
link = []
for rid, r in sl.items():
    if not isinstance(r, dict):
        continue
    pn = str(r.get('parameter') or '')
    if pn == 'Param28':
        n28 += 1
    if pn == 'touch_drag27':
        n27 += 1
    # 检查 listener 里有没有同时提到两者
    txt = json.dumps(r, ensure_ascii=False)
    if 'Param28' in txt and 'touch_drag27' in txt:
        link.append(rid)
print(f'  parameter==Param28 的行: {n28}')
print(f'  parameter==touch_drag27 的行: {n27}')
print(f'  同时提到两者的行: {len(link)}  {link[:5]}')

print()
print('=== 5. 全库搜 Param28 出现在哪些数据文件 ===')
import glob
for f in sorted(glob.glob(os.path.join(GV, '*.json'))):
    try:
        txt = io.open(f, encoding='utf-8', errors='replace').read()
    except Exception:
        continue
    c = txt.count('"Param28"')
    if c:
        print(f'  {os.path.basename(f):38s} {c} 次')