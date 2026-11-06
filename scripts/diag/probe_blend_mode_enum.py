#!/usr/bin/env python3
"""核实 `ship_l2d.json` 里 `mode` 的真实枚举语义（1=? / 2=? / 3=?）。

## 为什么这件事必须先查
```
本页 `MODE_TO_BLEND`（index.html L2798）把：
  mode=1 → BLEND_OVERRIDE
  mode=2 → BLEND_ADDITIVE
  mode=3 → BLEND_MULTIPLY
但**这是我（父代理）猜的映射**，没有任何证据。

而 Cubism 官方 `CubismParameterBlendMode` 枚举是：
  Override = 0 / Additive = 1 / Multiply = 2
⇒ 如果 ship_l2d 直接沿用这个枚举，那正确映射应是：
  mode=1 → Additive（不是 Override！）
  mode=2 → Multiply（不是 Additive！）
⇒ **两个映射完全错位** ⇒ 2310 行 + 195 行全部语义错误
```

## 判据
```
① `CubismParameterBlendMode` 在 il2cpp 符号表里是否存在
② 它的枚举成员名（Override / Additive / Multiply）是否存在，出现顺序如何
③ 真源 lua 里 `mode` 的来源与缺省值（`live2ddrag.lua:22`）
④ 真源 lua 里 `mode` 传给谁（EVENT_ADD_PARAMETER_COM）
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
META = os.path.join(ROOT, 'files', 'il2cpp', 'Metadata', 'global-metadata.dat')
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'


def main():
    data = open(META, 'rb').read()
    ss = [m.group().decode('ascii', 'ignore') for m in re.finditer(rb'[\x20-\x7e]{3,}', data)]
    blob = '\n'.join(ss)

    print('=' * 96)
    print('① CubismParameterBlendMode 是否存在')
    print('=' * 96)
    for k in ('CubismParameterBlendMode', 'ParameterBlendMode', 'BlendMode'):
        print(f'  {k:<30} {blob.count(k)} 次')

    print('\n' + '=' * 96)
    print('② 枚举成员名（Override / Additive / Multiply）在符号表里的位置')
    print('=' * 96)
    pos = {}
    for name in ('Override', 'Additive', 'Multiply'):
        idxs = [i for i, s in enumerate(ss) if s.strip() == name]
        pos[name] = idxs[:5]
        print(f'  {name:<12} 独立出现 {len(idxs)} 处，前5个索引 {idxs[:5]}')

    # 找三者同时出现的邻域（枚举定义块）
    print('\n  找「三者相邻」的块（那就是枚举定义）:')
    for name, idxs in pos.items():
        for i in idxs:
            lo, hi = max(0, i - 40), min(len(ss), i + 40)
            near = set(ss[lo:hi])
            hit = {n for n in ('Override', 'Additive', 'Multiply') if n in near}
            if len(hit) >= 2:
                print(f'    在 {name} @{i} 的 ±40 邻域里找到 {sorted(hit)}')
                ctx = [s.strip() for s in ss[max(0, i - 12):i + 12]]
                print(f'      邻域: {ctx}')
                break

    print('\n' + '=' * 96)
    print('③ 真源 lua 里 mode 的来源')
    print('=' * 96)
    lines = open(LUA, encoding='utf-8', errors='ignore').read().split('\n')
    for i, l in enumerate(lines):
        if 'mode' in l and ('.mode' in l):
            print(f'  L{i+1}: {l.strip()[:110]}')

    print('\n' + '=' * 96)
    print('④ ship_l2d.json 的 mode 分布')
    print('=' * 96)
    d = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'), encoding='utf-8'))
    from collections import Counter
    c = Counter(str(r.get('mode')) for r in d.values() if isinstance(r, dict))
    print(f'  {dict(c)}')

    # ⑤ 关键：mode=1 的行里，parameter 是不是"绝对目标值"？
    print('\n' + '=' * 96)
    print('⑤ mode=1 vs mode=2 的行特征对比（判「1 到底是不是 Override」）')
    print('=' * 96)
    for want in ('1', '2'):
        rows = [(k, r) for k, r in d.items() if isinstance(r, dict) and str(r.get('mode')) == want][:6]
        print(f'\n  mode={want} 样本 {len(rows)} 条:')
        for k, r in rows:
            print(f'    param={str(r.get("parameter")):<22} start={r.get("start_value")} '
                  f'range={r.get("range")} at={json.dumps(r.get("action_trigger"), ensure_ascii=False)[:50]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())