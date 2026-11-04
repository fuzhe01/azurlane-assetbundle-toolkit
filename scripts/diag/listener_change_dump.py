#!/usr/bin/env python3
"""查那 17 条 listener_data 的 change 内容为什么生成不出 state_sets。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

IDS = [10517404, 10710233, 10710234, 10716104, 20703701, 20703722,
       30716110, 30716134, 50302164, 70502214, 70502218, 70502222,
       70502234, 80503263, 119901129, 119901135, 960012124]

print('=' * 90)
print('17 条缺口的 change 内容')
print('=' * 90)

for r in rows:
    if r.get('id') not in IDS:
        continue
    ld = r.get('listener_data')
    p = r.get('parameter')
    print(f'\nid={r.get("id")} draw={r.get("draw_able_name")!r} param={p!r}')
    print(f'  type={ld.get("type") if isinstance(ld, dict) else "?"}')
    print(f'  change={json.dumps(ld.get("change") if isinstance(ld, dict) else None, ensure_ascii=False)[:300]}')
    # 手动模拟导出逻辑
    sets = {}
    if isinstance(ld, dict) and ld.get('change'):
        for entry in ld['change']:
            if not (isinstance(entry, list) and len(entry) >= 3):
                continue
            acts, val = entry[1], entry[2]
            if not isinstance(acts, list):
                acts = [acts]
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                continue
            for a in acts:
                if isinstance(a, str):
                    sets[a] = val
    print(f'  → 模拟结果 sets={json.dumps(sets, ensure_ascii=False)[:200]}  (空={not sets})')
