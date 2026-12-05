"""查 feiteliekaer_4 里 touch_drag27 的全部同 draw 行（可能被我们合并/丢弃）。

## 假设
真源 ship_l2d 里「同一个 draw_able_name」可以有多行（§232 已记 48 组）。
如果 TouchDrag23 或 TouchDrag27 有多行，而我们只保留了第一行，
就会丢掉「另一行把 touch_drag27 设成别值」这条路径。

## 同时查
touch_drag27 / touch_drag26 / TouchDrag23 / TouchDrag24 相关的**全部行**，
以及它们的 listener_data 第 4 元是否写过非 1（虽然前面查过全库是 1，但按 draw 分组再看一遍）。
"""
import json
import os
from collections import defaultdict

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                  'ship_l2d_map.json'), encoding='utf-8'))
RAW = json.load(open(os.path.join(ROOT, 'inputs', 'azdata',
                                  'ship_l2d.json'), encoding='utf-8'))

MODEL = 'feiteliekaer_4'
SKIN = 403143

print('=' * 76)
print('① 我们产物 ship_l2d_map 里 feiteliekaer_4 与 tv 相关的行')
print('=' * 76)
rows = MAP.get(MODEL) or []
by_draw = defaultdict(list)
for r in rows:
    d = str(r.get('draw') or '').lower()
    if d in ('touchdrag23', 'touchdrag24', 'touchdrag25', 'touchdrag26', 'touchdrag27'):
        by_draw[d].append(r)
for d in sorted(by_draw):
    print('\n  ── %s（%d 行）──' % (d, len(by_draw[d])))
    for r in by_draw[d]:
        ld = r.get('listener_data')
        print('     param=%-14s at=%s' % (r.get('param'), json.dumps(r.get('at'), ensure_ascii=False)))
        if ld:
            print('       listener=%s' % json.dumps(ld, ensure_ascii=False)[:170])

print()
print('=' * 76)
print('② 源包 ship_l2d.json 里 skin 403143 的 TV 相关行（原始，未经我们导出）')
print('=' * 76)
raw_rows = []
for k, v in RAW.items():
    if v.get('ship_skin_id') != SKIN:
        continue
    d = str(v.get('draw_able_name') or '').lower()
    if d in ('touchdrag23', 'touchdrag24', 'touchdrag25', 'touchdrag26', 'touchdrag27'):
        raw_rows.append((d, v))
print('  共 %d 行' % len(raw_rows))
by_draw2 = defaultdict(list)
for d, v in raw_rows:
    by_draw2[d].append(v)
for d in sorted(by_draw2):
    print('\n  ── %s（%d 行）──' % (d, len(by_draw2[d])))
    for v in by_draw2[d]:
        print('     id=%-10s parameter=%-14s type=%s' % (
            v.get('id'), v.get('parameter'), (v.get('action_trigger') or {}).get('type')))
        at = v.get('action_trigger')
        if at:
            print('       action_trigger=%s' % json.dumps(at, ensure_ascii=False))
        ld = v.get('listener_data')
        if ld:
            print('       listener_data=%s' % json.dumps(ld, ensure_ascii=False))

print()
print('=' * 76)
print('③ 该皮肤全部行的 type 分布（看有没有漏掉的 type）')
print('=' * 76)
from collections import Counter
tc = Counter()
for k, v in RAW.items():
    if v.get('ship_skin_id') != SKIN:
        continue
    at = v.get('action_trigger') or {}
    tc[at.get('type')] += 1
print('  ', dict(sorted(tc.items(), key=lambda x: (x[0] is None, x[0]))))
