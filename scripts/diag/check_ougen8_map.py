#!/usr/bin/env python3
"""S637 核对 `ougen_8` 的 40 条 type=2 真源行，在 ship_l2d_map.json 里是否齐全。

## 逻辑
```
type=2 = DRAG_CLICK_ACTION（点击触发）
产品执行路径：STATE_TOGGLES ← ship_l2d_map.json 的 kind==='circle' 条目
⇒ 若 map 里缺条目或 kind 不是 circle ⇒ **点击后什么都不发生 / 落到动作支去播错动作**

两种 type=2 形态（S636 实测）:
  · {"action":"touch_idleN","type":2}  ⇒ 播动作（param='empty'）
  · {"circle":true,"target":N,"type":2} ⇒ 切参数（有 param）
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
MODEL = 'ougen_8'


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    mp = json.load(open(MAP, encoding='utf-8'))

    rows = mp.get(MODEL) or []
    print('=' * 92)
    print('S637 %s：map 里 %d 行' % (MODEL, len(rows)))
    print('=' * 92)

    import collections
    c = collections.Counter(r.get('kind') for r in rows)
    print('  kind 分布: %s' % dict(c))
    print('  含 state_sets 的行: %d'
          % sum(1 for r in rows if r.get('state_sets')))
    print('  含 action 的行: %d' % sum(1 for r in rows if r.get('action')))
    print('')

    # 列出 circle 行（这是点击切参数的）
    circ = [r for r in rows if r.get('kind') == 'circle']
    print('  kind=circle 行 %d 个:' % len(circ))
    for r in circ[:24]:
        print('    draw=%-16r param=%-14r range=%s ss=%s'
              % (str(r.get('draw')), str(r.get('param')), r.get('range'),
                 json.dumps(r.get('state_sets'), ensure_ascii=False)[:40]))
    print('')

    # 真源 type=2 且带 action 的行（播动作型）
    print('  真源 type=2 带 action 的行（产品应走"动作支"）:')
    n = 0
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        at = v.get('action_trigger')
        if not (isinstance(at, dict) and at.get('type') == 2):
            continue
        if str(v.get('ship_skin_id')) != '403037':
            continue
        act = at.get('action')
        draw = v.get('draw_able_name')
        if act:
            n += 1
            if n <= 20:
                print('    row=%-10s draw=%-16r action=%-14r param=%-10r'
                      % (k, draw, act, v.get('parameter')))
    print('    （type=2 带 action 共 %d 行）' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())