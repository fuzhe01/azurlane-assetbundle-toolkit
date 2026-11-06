#!/usr/bin/env python3
"""判 `mode=2`（Additive）的 195 行是「事件触发」还是「每帧推进」——决定 1.3 能否安全实现。

## 为什么必须先分这个
```
真源 `live2dpainting.lua:350`：
    liveCom:AddParameterValue(com, start, uv2[mode])
其中 uv2[2] = CubismParameterBlendMode.Additive
⇒ Cubism 的 Additive 语义 = **在当前值上加**（core.addParameterValueById）

**调用点是 `EVENT_ADD_PARAMETER_COM`（事件），不是每帧。**
⇒ 只在事件时刻加一次

但本页 `paramExec.commit` 是**每帧**跑的
⇒ 若每帧 Additive，值会**累积爆炸**
⇒ 所以必须先知道 195 行是「一次性事件」还是「每帧推进」
```

## 分类判据（看 action_trigger.type / kind）
```
type=2 + circle  → 点击开关（一次性）
type=1           → 点击播动作
type=7           → listener 事件
kind=drag        → 拖动（每帧推进）← **这类最危险**
```
"""
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def main():
    d = json.load(open(D, encoding='utf-8'))

    def cls(r):
        at = r.get('action_trigger')
        if isinstance(at, str):
            try:
                at = json.loads(at) if at.strip() else {}
            except Exception:
                at = {}
        if not isinstance(at, dict):
            at = {}
        t = at.get('type')
        if at.get('circle'):
            return f'circle/type{t}'
        if r.get('offset_x') or r.get('offset_y'):
            return 'drag(offset)'
        return f'other/type{t}'

    print('=' * 96)
    print('mode=2（Additive）195 行的类型分布')
    print('=' * 96)
    m2 = [(k, r) for k, r in d.items() if isinstance(r, dict) and str(r.get('mode')) == '2']
    c = Counter(cls(r) for _, r in m2)
    for k, v in c.most_common():
        print(f'  {k:<24} {v}')
    print(f'  合计 {len(m2)}')

    print('\n' + '=' * 96)
    print('mode=1（Override）2310 行的类型分布（对照）')
    print('=' * 96)
    m1 = [(k, r) for k, r in d.items() if isinstance(r, dict) and str(r.get('mode')) == '1']
    c1 = Counter(cls(r) for _, r in m1)
    for k, v in c1.most_common():
        print(f'  {k:<24} {v}')
    print(f'  合计 {len(m1)}')

    print('\n' + '=' * 96)
    print('【关键】mode=2 里「每帧推进」的 drag 类（最危险的那批）')
    print('=' * 96)
    drags = [(k, r) for k, r in m2 if 'drag' in cls(r)]
    print(f'  数量 {len(drags)}')
    for k, r in drags[:10]:
        print(f'    id={k:<10} param={str(r.get("parameter")):<20} '
              f'off=({r.get("offset_x")},{r.get("offset_y")}) range={r.get("range")}')

    print('\n' + '=' * 96)
    print('【关键】mode=2 里 start_value 的分布（Additive 的基准）')
    print('=' * 96)
    sv = Counter(str(r.get('start_value')) for _, r in m2)
    print(f'  {dict(sv)}')

    print('\n' + '=' * 96)
    print('【判读】')
    print('=' * 96)
    print('''  · 若 mode=2 里 drag 类 = 0 ⇒ Additive 只在事件（点击）时发生 ⇒ 实现风险低
  · 若 drag 类 > 0               ⇒ 每帧累加会爆炸 ⇒ 必须区分「事件时刻 vs 每帧」
  · 若 start_value 几乎全是 0    ⇒ Additive 加 0 = 无操作 ⇒ 可能只是"占位语义"，
                                     真正生效靠拖动产生的 c.val ⇒ 更要小心''')
    return 0


if __name__ == '__main__':
    sys.exit(main())