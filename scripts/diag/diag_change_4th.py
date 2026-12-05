"""查 touch_drag26/27 的 listener change 第 4 元（actionListIndex 复位值）。

## 真源依据（live2ddrag.lua L142 / L167-170）
```lua
slot19 = #slot15 >= 4 and slot15[4] or 1        -- 第 4 元，缺省 1
if slot19 and slot19 > 0 then
    slot9 = true
    slot0.actionListIndex = slot19               -- 直接把连点下标设为 1
end
```
⇒ change 第 4 元 = 命中时把 `actionListIndex` 设成该值（缺省 1）。

## 同时查
① 全库 change 条目的第 4 元分布（谁在用）
② related: type 6 的 action_list 长度（回绕周期）
③ touch_drag27 是否有 action_list（若有 ⇒ 1-2-3-1-2-3 是 actionListIndex 在走）
"""
import json
import os
from collections import Counter

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                  'ship_l2d_map.json'), encoding='utf-8'))

print('=== ① 全库 listener change 第 4 元分布 ===')
c4 = Counter()
samples = []
for m, rows in MAP.items():
    for r in rows or []:
        ld = r.get('listener_data') or {}
        for ch in (ld.get('change') or []):
            if not isinstance(ch, list):
                continue
            v = ch[3] if len(ch) >= 4 else 1
            c4[v] += 1
            if len(ch) >= 4 and len(samples) < 10:
                samples.append((m, r.get('param'), json.dumps(ch, ensure_ascii=False)))
print('  第4元取值分布:', dict(c4))
print('  显式写了第4元的样例:')
for s in samples:
    print('    %-22s %-14s %s' % s)

print()
print('=== ② feiteliekaer_4 的完整 change（含第4元）===')
for r in (MAP.get('feiteliekaer_4') or []):
    ld = r.get('listener_data') or {}
    chs = ld.get('change')
    if not chs:
        continue
    print('  param=%-16s type=%s' % (r.get('param'), ld.get('type')))
    for ch in chs:
        n4 = ch[3] if len(ch) >= 4 else '(缺省1)'
        print('     mode=%s names=%s val=%s 第4元=%s'
              % (ch[0], ch[1], ch[2], n4))
    print()

print('=== ③ 有 action_list 的行（type 6 连点循环）===')
for r in (MAP.get('feiteliekaer_4') or []):
    at = r.get('at') or {}
    if at.get('action_list'):
        al = at['action_list']
        print('  param=%-16s type=%s  action_list 长度=%d'
              % (r.get('param'), at.get('type'), len(al)))
        for i, item in enumerate(al, 1):
            print('     [%d] %s' % (i, json.dumps(item, ensure_ascii=False)[:90]))
