#!/usr/bin/env python3
"""S650 关键分辨：哪些区的中心点被**别的 draw 的**装扮热区抢占（这才是真缺陷）。

## 真源事实（S649 已确认）
```
TouchDrag17 那一行 = {"circle":true,"target":1,"type":2}, parameter=ShoseOff
⇒ 它本身就是「切参数」语义，产品走 costumeToggle **正确**
⇒ 但 TouchBody / TouchSpecial / TouchIdle1 / TouchIdle20 / TouchIdle7
   这些区**自己有 action 行**（真源 type=2 + action）
   ⇒ 若它们被 **ShoseOff/Stock1 等别的 draw 的热区** 抢占 ⇒ **真缺陷**
```

## 判据
```
对每个「有 action 的区」：
  ① 中心点装扮热区命中的 param（S648 已测）
  ② 该 param 的**拥有者 draw**（真源 parameter→draw_able_name）
  ③ 若拥有者 draw ≠ 本区 ⇒ **跨区抢占** ⇒ 真缺陷
  ④ 若拥有者 draw == 本区 ⇒ 同区双语义（真源如此）⇒ 需看 at 是否同时有 action
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SID = '403037'

# S648 实测（区名 → 中心点装扮热区命中的 param）
S648 = {
    'TouchHead': None,
    'TouchBody': 'Stock1',
    'TouchSpecial': 'Param26',
    'TouchDrag11': None,
    'TouchDrag15': 'Stock1',
    'TouchDrag17': 'ShoseOff',
    'TouchIdle1': 'Stock2',
    'TouchIdle14': None,
    'TouchIdle20': 'Cloth2',
    'TouchIdle7': 'Stock1',
}


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    rows = {}
    for k, v in raw.items():
        if not isinstance(v, dict) or str(v.get('ship_skin_id')) != SID:
            continue
        draw = str(v.get('draw_able_name') or '')
        if draw:
            rows[k] = v
    # draw(小写) -> 行
    by_draw = {}
    for k, v in rows.items():
        by_draw.setdefault(str(v.get('draw_able_name')).lower(), []).append((k, v))
    # param -> 拥有者 draw
    owner = {}
    for k, v in rows.items():
        p = str(v.get('parameter') or '')
        if p and p != 'empty':
            owner.setdefault(p.lower(), []).append(str(v.get('draw_able_name')))

    print('=' * 94)
    print('S650 跨区装扮抢占核对')
    print('=' * 94)
    print('  %-16s %-14s %-22s %-18s %s'
          % ('区名', '本区action', '命中装扮param', 'param拥有者draw', '判定'))
    bad = []
    same = []
    okd = []
    for name, cparam in S648.items():
        d = name.lower()
        ent = by_draw.get(d) or []
        act = None
        for k, v in ent:
            at = v.get('action_trigger')
            if isinstance(at, dict):
                a = at.get('action')
                if a:
                    act = (a if isinstance(a, str) else str(a))
                    break
        # 若 map 没 action，回真源查（S650b：修口径，map 可能只存 kind）
        if act is None:
            for k, v in rows.items():
                if str(v.get('draw_able_name') or '').lower() != d:
                    continue
                at = v.get('action_trigger')
                if isinstance(at, dict) and at.get('action'):
                    act = str(at.get('action'))
                    break
        owners = owner.get((cparam or '').lower()) or []
        if not cparam:
            verd = '无装扮命中'
            okd.append(name)
        elif owners and all(o.lower() == d for o in owners):
            verd = '同区（真源双语义）'
            same.append(name)
        elif act:
            verd = '**跨区抢占且有action ⇒ 真缺陷**'
            bad.append(name)
        else:
            verd = '跨区抢占（但本区无action）'
            bad.append(name)
        print('  %-16s %-14s %-22s %-18s %s'
              % (name, str(act), str(cparam), ','.join(owners)[:18], verd))

    print('')
    print('  ✅ 无装扮命中（走动作）      : %s' % okd)
    print('  ⚪ 同区双语义（真源如此）    : %s' % same)
    print('  ❌ **跨区抢占（真缺陷）**    : %s' % bad)
    return 0


if __name__ == '__main__':
    sys.exit(main())