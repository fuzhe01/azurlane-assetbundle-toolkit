#!/usr/bin/env python3
"""WF-16 第 22 步（静态审计）：`type=3` 的行为守护。

## 为什么需要静态判据
动态判据（`verify_type3_action_list_ring.py`）证明"当前行为对"，
但挡不住**旧实现被复制回来**（本项目多次出现"改好的代码被后一轮覆盖"）。

## 2026-11-13 重写（审核 R2）
初版 S2/S3 只数标识符出现次数（`blk.count('actionListIdx')>=1`），
把写入换成注释/死变量仍 PASS —— 属 DoD 6.5 禁止的「读状态标签」。
现在全部改成**语句形态断言**（正则要求真实语句结构），并跟着代码结构更新目标：
按住逻辑已从 `t===3` 分支移到 `_type3HoldTick`（真源 :1049 是每帧判定）。

## 判据（五条）
```
S1 `t===3`（松手路径）不得出现 setTimeout —— 旧实现会一次播完整条时间轴
S2 `_type3DownStart` 必须有 `actionListIdx[...] = 0`（真源 :249 按下重置索引）
S3 `_type3HoldTick` 必须有按住门槛比较（`elapsed < need`，真源 :1049）
S4 `_type3HoldTick` 必须有索引推进写入（真源 :461-467）
S5 `_type3NeedMs` 必须**顶层 time 优先**（真源 :992-996），
   即函数体里 `at.time` 的判定出现在 `cell.time` 之前
```

## 阴性对照（已验，见 ledger 第九节）
旧实现（`git show 1bf7908:gallery_src/index.html`）的 `t===3` 分支：
`setTimeout=1 / forEach=1 / actionListIdx=0 / _heldMsForFire=0`
⇒ S1 红、且 S2/S3/S4 目标函数当时不存在 ⇒ 全红。**判据有区分力。**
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


def block_after(src, start_pat, max_len=4000):
    """从 start_pat 命中处开始，取到配对大括号结束的代码块。"""
    m = re.search(start_pat, src)
    if not m:
        return None
    i = m.start()
    depth = 0
    started = False
    for j in range(i, min(i + max_len, len(src))):
        ch = src[j]
        if ch == '{':
            depth += 1
            started = True
        elif ch == '}':
            depth -= 1
            if started and depth == 0:
                return src[i:j + 1]
    return src[i:i + max_len]


def main():
    a = assertkit.Assert('type=3 静态审计')
    src = open(SRC, encoding='utf-8', errors='replace').read()

    # ── S1：松手分支不得批量播 ────────────────────────────────
    blk3 = block_after(src, r'if\(t===3 && Array\.isArray\(am\.action_list\)')
    a.check('能定位 t===3（松手路径）分支', {'found': blk3 is not None},
            ok=(blk3 is not None))
    if blk3:
        n_st = blk3.count('setTimeout')
        print('  t===3 分支 %d 字符, setTimeout=%d' % (len(blk3), n_st))
        a.check('S1 t===3 松手路径不得出现 setTimeout（旧实现会批量播整条时间轴）',
                {'setTimeout': n_st}, ok=(n_st == 0))

    # ── S2：按起重置索引 ──────────────────────────────────────
    blk_down = block_after(src, r'const _type3DownStart=')
    a.check('能定位 _type3DownStart', {'found': blk_down is not None},
            ok=(blk_down is not None))
    if blk_down:
        m2 = re.search(r'actionListIdx\[[^\]]+\]\s*=\s*0', blk_down)
        a.check('S2 _type3DownStart 必须有 `actionListIdx[...] = 0`'
                '（真源 live2ddrag.lua:249 按下重置索引）',
                {'matched': (m2.group(0) if m2 else None)}, ok=(m2 is not None))

    # ── S3 / S4：按住连播 ─────────────────────────────────────
    blk_tick = block_after(src, r'const _type3HoldTick=')
    a.check('能定位 _type3HoldTick', {'found': blk_tick is not None},
            ok=(blk_tick is not None))
    if blk_tick:
        print('  _type3HoldTick %d 字符' % len(blk_tick))
        m3 = re.search(r'_el\s*<\s*need|_t3Hold\.base\s*<\s*need', blk_tick)
        a.check('S3 _type3HoldTick 必须有按住门槛比较（`elapsed < need`，'
                '真源 :1049）', {'matched': (m3.group(0) if m3 else None)},
                ok=(m3 is not None))
        m4 = re.search(r'actionListIdx\[[^\]]+\]\s*=\s*\(', blk_tick)
        a.check('S4 _type3HoldTick 必须有索引推进写入'
                '（`actionListIdx[...] = (i===n-1)?0:(i+1)`，真源 :461-467）',
                {'matched': (m4.group(0) if m4 else None)}, ok=(m4 is not None))

    # ── S5：顶层 time 优先 ────────────────────────────────────
    blk_need = block_after(src, r'const _type3NeedMs=')
    a.check('能定位 _type3NeedMs', {'found': blk_need is not None},
            ok=(blk_need is not None))
    if blk_need:
        i_at = blk_need.find('at.time')
        i_cell = blk_need.find('cell.time')
        a.check('S5 _type3NeedMs 必须**顶层 time 优先**（真源 :992-996）：'
                '`at.time` 的判定必须出现在 `cell.time` 之前',
                {'atTimePos': i_at, 'cellTimePos': i_cell},
                ok=(i_at >= 0 and i_cell >= 0 and i_at < i_cell))
    return a.finish()


if __name__ == '__main__':
    sys.exit(0 if main() is True else 1)
