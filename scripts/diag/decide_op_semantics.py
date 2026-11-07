#!/usr/bin/env python3
"""S555 用数据侧证据判定 `slot15[1]` 的 1/2 哪个是「相对」，哪个是「绝对」。

## 为什么不能用 lua 的 uv0/uv1 字面比较
```
Lua 反编译里 `uv0`/`uv1` 是**每个闭包独立的 upvalue 索引**。
  L16  `uv0 = { Live2DPainting.DRAG_DOWN_ACTION }` = 表 {3}    ← 在 Ctor 内
  L147 `if slot16 == uv0`                                    ← 在 onListenerEvent 内
⇒ **两个 uv0 指向完全不同的东西**，不能互相代入
⇒ 必须用**数据侧语义**判定 1/2 谁是相对
```

## 判据（两条独立的旁证）
```
① op=2 的条目里，值应**落在 range 内的档位**上（绝对语义）
   若 op=2 出现"超出 range 的值" ⇒ 它不可能是绝对
② op=1 的条目里，值应**是步进量**（相对语义：加在 parameterTargetValue 上）
   若 op=1 出现"在窄 range 上极大的值"（如 range[0,10] 上 -10）⇒ 只能是相对
   （-10 作为绝对值会被 clamp 成 0 毫无意义；作为"减 10"正好清零）
```

## 本脚本只读真源，不跑浏览器
"""
import json
import os
import sys
import collections

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def main():
    raw = json.load(open(RAW, encoding='utf-8'))
    print('=' * 88)
    print('S555 op=1 / op=2 语义判定（数据侧旁证）')
    print('=' * 88)

    stats = {1: [], 2: []}
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        ld = v.get('listener_data')
        if not isinstance(ld, dict):
            continue
        ch = ld.get('change')
        if not isinstance(ch, list):
            continue
        for tri in ch:
            if not isinstance(tri, list) or len(tri) < 3:
                continue
            op = tri[0]
            val = tri[2]
            if op not in (1, 2) or not isinstance(val, (int, float)):
                continue
            rng = v.get('range')
            if not isinstance(rng, list) or len(rng) < 2:
                continue
            stats[op].append((val, float(rng[0]), float(rng[1]),
                              v.get('parameter'), k))

    for op in (1, 2):
        rows = stats[op]
        print('\n[op=%d] 共 %d 条' % (op, len(rows)))
        if not rows:
            continue
        # 值是否落在 range 内
        in_range = [r for r in rows if r[1] <= r[0] <= r[2]]
        out_range = [r for r in rows if not (r[1] <= r[0] <= r[2])]
        print('   值落在 range 内 : %d (%.0f%%)' % (len(in_range),
              100 * len(in_range) / len(rows)))
        print('   值**超出** range : %d (%.0f%%)' % (len(out_range),
              100 * len(out_range) / len(rows)))
        if out_range:
            print('   超出的样本（前 6）:')
            for val, lo, hi, pname, rid in out_range[:6]:
                print('      val=%-8s range=[%s,%s] param=%-14s row=%s'
                      % (val, lo, hi, pname, rid))
        # 值分布
        c = collections.Counter(r[0] for r in rows)
        print('   值分布（前 8）: %s' % dict(c.most_common(8)))

    print('')
    print('=' * 88)
    print('判读：')
    o1_out = len([r for r in stats[1] if not (r[1] <= r[0] <= r[2])])
    o2_out = len([r for r in stats[2] if not (r[1] <= r[0] <= r[2])])
    print('  op=1 超出 range: %d / %d' % (o1_out, len(stats[1])))
    print('  op=2 超出 range: %d / %d' % (o2_out, len(stats[2])))
    if o1_out > 0 and o2_out == 0:
        print('  ⇒ **op=1 = 相对**（有超出 range 的步进量，只可能是"加在目标值上"）')
        print('  ⇒ **op=2 = 绝对**（全部落在 range 内，可直接作为目标值）')
        print('  ⇒ 生成器按 op=1 相对 / op=2 绝对解释是**正确的** ✅')
    elif o1_out == 0 and o2_out > 0:
        print('  ⇒ **op=1 = 绝对 / op=2 = 相对** ⇒ 生成器**解释反了**，必须整体修正')
    else:
        print('  ⇒ 两侧都有超出/都不超出 ⇒ **数据侧不足以判定**，需另找判据')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())