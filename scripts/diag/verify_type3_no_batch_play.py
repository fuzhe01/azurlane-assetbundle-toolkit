#!/usr/bin/env python3
"""WF-16 第 22 步（静态审计）：`type=3` 不得再用「批量 setTimeout 播整条时间轴」。

## 为什么需要这条静态判据
动态判据（`verify_type3_action_list_ring.py`）只能证明"当前行为对"，
无法阻止**旧实现被复制回来**（本项目历史上多次出现"改好的代码被后一轮覆盖"）。
旧实现特征是：type=3 分支里用 `forEach` + `setTimeout` 把 action_list 全播一遍。

## 判据（三条，全部据实扫描源码文本）
```
S1 `t===3` 分支的代码区间内 **不得出现 `setTimeout`**
S2 该区间必须出现 `actionListIdx`（环推进索引），否则说明又变回一次性播放
S3 该区间必须出现 `_heldMsForFire`（按住门槛），否则丢了 time 判据
```

## 为什么按「区间」扫而不是全文扫
`setTimeout` 在本页有大量合法用法（动作列表、节流等），全文扫会误报。
只扫 `if(t===3 && Array.isArray(am.action_list)` 到其配对大括号之间。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import assertkit  # noqa: E402

SRC = os.path.join(ROOT, 'gallery_src', 'index.html')


def type3_block(src):
    """返回 t===3 分支的代码文本（大括号配对）。"""
    m = re.search(r'if\(t===3 && Array\.isArray\(am\.action_list\)', src)
    if not m:
        return None
    i = m.start()
    depth = 0
    started = False
    for j in range(i, min(i + 4000, len(src))):
        ch = src[j]
        if ch == '{':
            depth += 1
            started = True
        elif ch == '}':
            depth -= 1
            if started and depth == 0:
                return src[i:j + 1]
    return src[i:i + 4000]


def main():
    a = assertkit.Assert('type=3 静态审计（不得批量播放）')
    src = open(SRC, encoding='utf-8', errors='replace').read()

    blk = type3_block(src)
    a.check('能定位到 t===3 分支代码区间', {'found': blk is not None}, ok=(blk is not None))
    if not blk:
        return a.finish()

    n_settimeout = blk.count('setTimeout')
    n_idx = blk.count('actionListIdx')
    n_held = blk.count('_heldMsForFire')
    n_foreach = blk.count('forEach')

    print('  t===3 分支长度 %d 字符' % len(blk))
    print('  setTimeout=%d  forEach=%d  actionListIdx=%d  _heldMsForFire=%d'
          % (n_settimeout, n_foreach, n_idx, n_held))

    a.check('S1 t===3 分支内不得出现 setTimeout（旧实现会批量播整条时间轴）',
            {'setTimeout': n_settimeout, 'forEach': n_foreach}, ok=(n_settimeout == 0))
    a.check('S2 t===3 分支必须使用 actionListIdx（环推进索引）',
            {'actionListIdx': n_idx}, ok=(n_idx >= 1))
    a.check('S3 t===3 分支必须使用 _heldMsForFire（time 按住门槛）',
            {'_heldMsForFire': n_held}, ok=(n_held >= 1))
    return a.finish()


if __name__ == '__main__':
    sys.exit(0 if main() is True else 1)
