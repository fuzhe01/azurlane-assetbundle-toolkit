#!/usr/bin/env python3
"""查 offset_circle（圆形拖拽）的真源覆盖率，判断值不值得实现。"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

with open(r'D:\azurlane-assetbundle-toolkit\inputs\azdata\ship_l2d.json',
          encoding='utf-8') as f:
    d = json.load(f)
rows = [v for v in d.values() if isinstance(v, dict)]

print('=' * 84)
print('D 阶段：offset_circle（圆形拖拽）覆盖率')
print('=' * 84)

n = 0
for r in rows:
    oc = r.get('offset_circle')
    if oc not in (None, '', [], {}):
        n += 1
        print(f'  id={r.get("id")}  draw={r.get("draw_able_name")!r}  '
              f'param={r.get("parameter")!r}  mode={r.get("mode")}')
        print(f'    offset_circle = {json.dumps(oc, ensure_ascii=False)[:260]}')

print(f'\noffset_circle 非空行数: {n} / {len(rows)}')

# 反查：这行属于哪个 skin / 模型
if n:
    skin_id = None
    for r in rows:
        if r.get('offset_circle') not in (None, '', [], {}):
            skin_id = r.get('ship_skin_id')
            break
    print(f'  所属 ship_skin_id: {skin_id}')
    try:
        with open(r'D:\azurlane-assetbundle-toolkit\inputs\azdata\azdata_ship_skin_template.json',
                  encoding='utf-8') as f:
            skin = json.load(f)
        for k, v in skin.items():
            if isinstance(v, dict) and v.get('id') == skin_id:
                print(f'  → painting = {v.get("painting")!r}')
                break
    except Exception as e:
        print(f'  反查失败: {e}')

print('\n【结论】')
if n <= 1:
    print(f'  ⚠️ offset_circle 只有 {n} 行 ⇒ 覆盖率 {n}/{len(rows)} = {n/len(rows)*100:.2f}%')
    print('  ⇒ **不值得实现**（收益极低，且实现要新增圆形角度计算分支）')
    print('  ⇒ 记录为「游戏有圆形拖拽机制但只配了 1 个区」')
else:
    print(f'  offset_circle {n} 行，覆盖率 {n/len(rows)*100:.1f}%')
    print('  ⇒ 需进一步评估')
