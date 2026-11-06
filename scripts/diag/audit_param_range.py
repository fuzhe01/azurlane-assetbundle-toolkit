#!/usr/bin/env python3
"""核实：`ougen_8` 自己有没有 `parameter_range`（按播放前参数选动画的真源机制）。

## 为什么要核这一条
子代理报告发现「参数敏感动作选择」的真实样本是 `mojiaduoer_3`（skin 901072）：
```
90107223 action=touch_idle11  parameter_range=["touch_idle12",[0,120]]   type=10
90107222 action=touch_idle8   parameter_range=["touch_idle12",[120,201]] type=10
```
但**用户报的是 `ougen_8`**。若 `ougen_8` 没有这种行，
则「心形固定」在 ougen_8 上走的是另一条机制（`state_sets`，我已修）。
⇒ 必须分开，不能把两个模型的机制混为一谈。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SKIN = os.path.join(ROOT, 'inputs', 'azdata', 'ship_skin_template.json')


def main():
    l2d = json.load(open(SRC, encoding='utf-8'))
    skin = json.load(open(SKIN, encoding='utf-8'))

    id2paint = {}
    for k, v in skin.items():
        if not isinstance(v, dict):
            continue
        try:
            id2paint[int(k)] = v.get('painting') or ''
        except (TypeError, ValueError):
            pass

    TYPES = (9, 10, 11, 13)
    print('=' * 92)
    print('全库：`action_trigger` 带 parameter / num / parameter_range 的行（按模型归类）')
    print('=' * 92)

    by_model = {}
    for rid, r in l2d.items():
        if not isinstance(r, dict):
            continue
        at = r.get('action_trigger')
        if not isinstance(at, dict):
            continue
        t = at.get('type')
        if t not in TYPES:
            continue
        has = any(k in at for k in ('parameter', 'num', 'parameter_range'))
        if not has:
            continue
        sid = r.get('ship_skin_id')
        key = id2paint.get(sid) or f'<未映射 skin {sid}>'
        e = by_model.setdefault(key, [])
        e.append({
            'id': rid, 'type': t,
            'action': at.get('action'),
            'parameter': at.get('parameter'),
            'num': at.get('num'),
            'parameter_range': at.get('parameter_range'),
            'trigger_name': at.get('trigger_name'),
            'trigger_index': at.get('trigger_index'),
            'trigger_rate': at.get('trigger_rate'),
            'draw': r.get('draw_able_name'),
            'rowParam': r.get('parameter'),
        })

    print(f'\n  受影响的模型: **{len(by_model)}** 个')
    for m, rows in sorted(by_model.items(), key=lambda x: -len(x[1])):
        types = sorted({r['type'] for r in rows})
        print(f'    {m:<22} {len(rows):>3} 行  type={types}')

    print('\n' + '=' * 92)
    print('`ougen_8` 是否有这类行？')
    print('=' * 92)
    og = by_model.get('ougen_8')
    if og:
        for r in og:
            print(f'  {json.dumps(r, ensure_ascii=False)}')
    else:
        print('  **没有** ⇒ ougen_8 不走「按参数选动画」这条路')
        print('  ⇒ 用户报的「心形被固定」在 ougen_8 上走的是 state_sets（已按 §303 修）')
        print('  ⇒ 而子代理发现的 parameter_range 是**另一批模型**的机制，两者不能混谈')

    # 顺带：mojiaduoer_3 的完整样本（子代理给的关键证据，核一遍）
    print('\n' + '=' * 92)
    print('`mojiaduoer_3` 的 parameter_range 行（核实子代理结论）')
    print('=' * 92)
    for r in (by_model.get('mojiaduoer_3') or []):
        pr = r.get('parameter_range')
        print(f'  type={r["type"]} action={r["action"]:<16} pr={json.dumps(pr, ensure_ascii=False)}'
              f'  trig={r.get("trigger_name")}/{r.get("trigger_index")} rate={r.get("trigger_rate")}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
