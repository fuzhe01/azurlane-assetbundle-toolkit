#!/usr/bin/env python3
"""S638 逐条核对 ougen_8：真源 `draw→action` vs 产品 map 的 `draw→action`。

## 为什么这是核心
```
真源 ougen_8 有一批**错位**映射（S637 实测）：
  TouchIdle9  → touch_idle3     ← 不是 touch_idle9！
  TouchIdle3  → touch_idle4
  TouchIdle4  → touch_idle5
  TouchIdle6  → touch_idle7
  TouchIdle7  → touch_idle8
  TouchIdle8  → touch_idle9
⇒ 若产品按「TouchIdleN → touch_idleN」的编号轮转猜，
   那 6 个区就会**播错动作** ⇒ 用户报「点击判定区效果与游戏不一样」
```

## 本脚本
```
真源每一行 (draw_able_name, action, parameter) vs map 里同 draw 的条目
⇒ 列出所有不一致
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
SID = '403037'


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    mp = json.load(open(MAP, encoding='utf-8'))
    rows = mp.get('ougen_8') or []

    # map: draw -> row
    by_draw = {}
    for r in rows:
        d = str(r.get('draw') or '').lower()
        if d:
            by_draw.setdefault(d, []).append(r)

    print('=' * 94)
    print('S638 ougen_8：真源 draw→action vs 产品 map draw→action')
    print('=' * 94)

    bad = []
    ok = []
    missing = []
    for k, v in sorted(raw.items()):
        if not isinstance(v, dict):
            continue
        if str(v.get('ship_skin_id')) != SID:
            continue
        at = v.get('action_trigger')
        if not (isinstance(at, dict) and at.get('type') == 2):
            continue
        act = at.get('action')
        if not act:
            continue
        draw = str(v.get('draw_able_name') or '')
        if not draw:
            continue
        d = draw.lower()
        ent = by_draw.get(d)
        if not ent:
            missing.append((k, draw, act))
            continue
        m = ent[0]
        mact = m.get('action')
        # action 可能是数组
        if isinstance(mact, list):
            hit = act in [str(x) for x in mact] or act in mact
        else:
            hit = (str(mact) == str(act)) if mact is not None else False
        if hit:
            ok.append((draw, act))
        else:
            bad.append((k, draw, act, mact, m.get('kind')))

    print('  真源 type=2 带 action 行（本皮肤）: %d' % (len(ok) + len(bad) + len(missing)))
    print('  ✅ map 一致      : %d' % len(ok))
    print('  ❌ map 不一致    : %d' % len(bad))
    print('  ⚠️ map 缺该 draw : %d' % len(missing))
    print('')
    if bad:
        print('  === 不一致明细（这些点击会播错动作）===')
        for k, draw, act, mact, kind in bad:
            print('    row=%-10s draw=%-16r 真源 action=%-14r  map action=%-14r kind=%s'
                  % (k, draw, act, mact, kind))
    if missing:
        print('')
        print('  === map 缺该 draw（点击会走编号轮转兜底 ⇒ 可能播错）===')
        for k, draw, act in missing:
            print('    row=%-10s draw=%-16r 真源 action=%r' % (k, draw, act))
    print('')
    print('  === 一致的（前 20）===')
    for draw, act in ok[:20]:
        print('    %-16s → %s' % (draw, act))
    return 0


if __name__ == '__main__':
    sys.exit(main())