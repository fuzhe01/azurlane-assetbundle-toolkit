#!/usr/bin/env python3
"""S545 追 ankelejii_3/touch_drag1 在 build_ship_l2d_map.py 里走了哪条分支。

## 已知
```
真源 row 19903222: draw='TouchDrag1' param='touch_drag1'
                  action_trigger={'circle':True,'target':1,'type':2}
⇒ _is_circle=True ⇒ L157 的 override **不会触发**
⇒ 应走 L372 `if not _override and at.get('circle')` ⇒ kind='circle'

但实测 ship_l2d_map.json 里 ankelejqi_3 的 kind **全是 action**（25 行），
touch_drag1/9/18/19/20 **完全不在 map 里**

⇒ 两种可能：
   A. 该模型的行**根本没被遍历**（模型 key 映射失败）
   B. 行被遍历但**被某个更早的 continue 过滤掉**
```

## 本脚本：离线模拟该行的分类链路
"""
import importlib
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts'))


def main():
    raw = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    mp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                        encoding='utf-8'))

    print('=' * 86)
    print('S545 ankelejii_3/touch_drag1 分类链路')
    print('=' * 86)

    row = raw.get('19903222')
    print('\n[真源行 19903222]')
    for k in ('draw_able_name', 'parameter', 'action_trigger', 'mode',
              'start_value', 'range'):
        print('  %-18s %s' % (k, json.dumps(row.get(k), ensure_ascii=False)))

    print('\n[step1] _is_circle / _at_empty')
    at = row.get('action_trigger')
    is_circle = isinstance(at, dict) and at.get('circle') is True
    at_empty = (at is None) or (at == '') or (isinstance(at, dict) and not at)
    print('  _is_circle = %s   _at_empty = %s' % (is_circle, at_empty))
    print('  ⇒ L157 override 条件 (not _is_circle)=%s ⇒ **不会 override**'
          % (not is_circle))

    print('\n[step2] L372 circle 分支')
    print('  at.get(circle)=%s ⇒ 应 return ("circle", extra)' % at.get('circle'))

    print('\n[step3] 但 map 里 ankelejii_3 有 %d 行，kind 分布：'
          % len(mp.get('ankelejqi_3') or mp.get('ankelejqi_3') or []))
    rows = mp.get('ankeljqi_3') or mp.get('ankelejqi_3') or mp.get('ankeleiqi_3') or []
    import collections
    print('  %s' % dict(collections.Counter(r.get('kind') for r in rows)))
    print('  touch_drag1 在 map: %s'
          % any(str(r.get('param')) == 'touch_drag1' for r in rows))

    print('\n[step4] 模型 key 映射：真源填到哪个模型？')
    # ship_l2d_map 的 key 是模型 key；真源行 19903222 属于哪个模型由 ship_l2d_id 决定
    print('  ⇒ 需查 inputs/azdata 里 ship_l2d_id 的映射表')

    # 尝试读 ship_l2d_id
    for cand in ('ship_l2d_id.json', 'ship_l2d_id_map.json', 'ship_l2d.json'):
        p = os.path.join(ROOT, 'inputs', 'azdata', cand)
        if os.path.isfile(p):
            print('  找到 %s' % cand)

    print('')
    print('=' * 86)
    return 0


if __name__ == '__main__':
    sys.exit(main())