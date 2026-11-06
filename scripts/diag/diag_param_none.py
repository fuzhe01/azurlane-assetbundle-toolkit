#!/usr/bin/env python3
"""§358 诊断：`ship_l2d_map` 里那行 `param=None` 但带 `state_sets` 的**真实来源**。

## 已知
```
suweiaitongmeng_3 有 3 行都指向 touch_idle18：
  param='touch_drag16'  ⇒ state_sets 导出 ✅
  param='touch_drag17'  ⇒ 导出 ✅
  param=**None**        ⇒ state_sets **没导出** ❌（这行原本是 touch_drag2）
源数据（ship_l2d.json）里 touch_drag2 那行：param='touch_drag2'、change 含 touch_idle18=1
⇒ 中间某处把 parameter 变成了 None
```

## 本脚本查什么
```
① 这三行在 map 里的完整字段（看 `param` 与 `action` / `param_was_action`）
② `classify()` 里 `pname0 in grp` 的判定对 touch_drag2 是否成立
③ `_MOTION_GROUPS` 里到底有没有 touch_drag2
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    mp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    rows = mp.get('suweiaitongmeng_3') or []
    print(f'suweiaitongmeng_3 map 行数 {len(rows)}')
    print('\n=== 含 touch_idle18 的三行（完整）===')
    for r in rows:
        if not isinstance(r, dict):
            continue
        ss = r.get('state_sets') or {}
        if 'touch_idle18' not in ss:
            continue
        print(' ', json.dumps({k: r.get(k) for k in
                               ('draw', 'param', 'action', 'kind', 'type', 'param_was_action',
                                'state_sets', 'state_type')}, ensure_ascii=False)[:260])

    print('\n=== _MOTION_GROUPS 里有没有 touch_drag2 ===')
    # 复现 build 里的 _motion_groups_for
    try:
        import build_ship_l2d_map as B
        g = B._motion_groups_for('suweiaitongmeng_3')
        print(f'  动作组数 {len(g)}')
        for p in ('touch_drag2', 'touch_drag16', 'touch_drag17'):
            print(f'  {p:16s} ∈ groups: {p in g}')
    except Exception as e:
        print(f'  ✗ 无法复现: {e}')

    print('\n=== 源数据里 touch_drag2 那行的 parameter ===')
    sj = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    for k, r in sj.items():
        if not isinstance(r, dict):
            continue
        if str(r.get('parameter')) == 'touch_drag2' and r.get('ship_skin_id') == 705022:
            print(f'  id={k} parameter={r.get("parameter")!r} '
                  f'action_trigger={json.dumps(r.get("action_trigger"), ensure_ascii=False)[:60]}')
            break
    return 0


if __name__ == '__main__':
    sys.exit(main())