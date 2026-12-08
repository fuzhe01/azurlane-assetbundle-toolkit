"""自查：交互参数豁免集合覆盖了哪些参数（运行前静态分析）。

## 用户三个 bug 可能都跟「参数被复位/没豁免」有关
检查 feiteliekaer_4 的关键参数是否在豁免集合里：
- touch_drag23/24/27/26（TV 换台）
- touch_drag6/7/8（符纸）
- touch_idle23（有时无效）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 找 ship_l2d 里 feiteliekaer_4 的所有 parameter 行
p = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp', 'lua',
                 'CN', 'sharecfg', 'ship_l2d.lua')
lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')

# 找 ship_skin_id=403143 的块
blocks = []
i = 0
while i < len(lines):
    if 'ship_skin_id = 403143,' in lines[i]:
        start = i
        # 往前找到 pg.base.ship_l2d[
        while start > 0 and 'pg.base.ship_l2d[' not in lines[start]:
            start -= 1
        # 往后找到下一个 pg.base.ship_l2d[
        end = i + 1
        while end < len(lines) and 'pg.base.ship_l2d[' not in lines[end]:
            end += 1
        blocks.append((start, end))
        i = end
    else:
        i += 1

print(f'feiteliekaer_4 (skin 403143) 的 ship_l2d 块: {len(blocks)} 个')
keys = {}
for start, end in blocks:
    head = lines[start]
    m = re.search(r'ship_l2d\[(\d+)\]', head)
    bid = m.group(1) if m else '?'
    fields = {}
    for ln in lines[start:end]:
        mm = re.match(r'\s*(\w+)\s*=\s*(.+?),?\s*$', ln)
        if mm:
            fields[mm.group(1)] = mm.group(2).rstrip(',')
    keys[bid] = fields

print()
print(f'{"id":>8s} {"parameter":22s} {"kind":>6s} {"drag":>6s} {"range":14s} {"revert":>7s} {"save":>6s} {"ignoreAct":>9s}')
print('-' * 100)
for bid, f in sorted(keys.items()):
    param = f.get('parameter', '?').strip('"')
    if not any(x in param.lower() for x in ('drag6', 'drag7', 'drag8', 'drag23',
                                            'drag24', 'drag26', 'drag27', 'idle23')):
        continue
    print(f'{bid:>8s} {param:22s} {f.get("kind","?"):>6s} '
          f'{f.get("drag_direct","?"):>6s} '
          f'{str(f.get("range","?"))[:14]:14s} '
          f'{f.get("revert","?"):>7s} {f.get("save_parameter","?"):>6s} '
          f'{f.get("ignore_action","?"):>9s}')
