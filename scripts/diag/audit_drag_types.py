#!/usr/bin/env python3
"""系统核查：**每个 `type` 值在前端的实现状态**。

## 为什么需要这个工具（第 3 次同类误判之后）
前三轮我三次把「机制已实现」判成「整段缺失」，根因都是同一个：
```
我用 `grep 'type===11'` 这种**字面量**搜，而实际代码常常是
  `const t = rec.type; if(t===11) …`      ← 变量分派
或者
  `if(ty===7||ty===8||ty===10||ty===13…)` ← 链式或
⇒ 字面量 grep 必然漏，而「漏」就导致「误判成缺失」
```
## 本工具做法
不搜字面量，改为**按 type 值的出现位置**穷举：
```
① 从产物统计每个 type 的行数（事实基线）
② 在 index.html 里搜所有可能的分派点：
   · `=== N` / `== N` / `case N:`（N 为该 type 数字）
   · 以及 `ty===A||ty===B` 这类链（正则已覆盖）
③ 对每个 type 输出：行数 / 前端命中数 / 命中所在行号
```
⇒ 输出一张「type → 实现证据」表，人工只需核对「行数多但命中 0」的那些。
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
JS = ROOT + r'\gallery_src\index.html'
MAP = ROOT + r'\Output\gallery_v2\ship_l2d_map.json'

# 真源常量名（`live2dpainting.lua:44-59`）
NAMES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}


def main():
    d = json.load(open(MAP, encoding='utf-8'))
    cnt = Counter()
    for rows in d.values():
        for r in rows:
            if isinstance(r, dict):
                cnt[r.get('type')] += 1

    js = open(JS, encoding='utf-8').read().split('\n')

    print('=' * 96)
    print('每个 drag type 的前端实现状态（按数字穷举，不靠字面量 grep）')
    print('=' * 96)
    print(f'{"type":<5} {"真源常量":<26} {"行数":<6} {"前端命中":<8} 命中行号')
    print('-' * 96)

    suspicious = []
    for t in sorted([k for k in cnt if isinstance(k, int)]):
        name = NAMES.get(t, '?')
        # 三种写法：=== N / == N / case N:
        pats = [r'===\s*%d\b' % t, r'==\s*%d\b(?!\s*=)' % t, r'case\s+%d\s*:' % t]
        hits = []
        for i, line in enumerate(js):
            for p in pats:
                if re.search(p, line):
                    hits.append((i + 1, line.strip()[:72]))
                    break
        n_row = cnt[t]
        mark = ''
        if n_row >= 5 and not hits:
            mark = '  ← ⚠️ 行数多但零命中，需人工核查（可能又是"机制在但分派没接"）'
            suspicious.append((t, name, n_row))
        print(f'{t:<5} {name:<26} {n_row:<6} {len(hits):<8} '
              f'{(hits[0][0] if hits else "-")}{mark}')
        if hits and len(hits) <= 3:
            for ln, txt in hits:
                print(f'{"":<5} {"":<26} {"":<6} {"":<8} {ln}: {txt}')

    print()
    print('=' * 96)
    print('需人工核查的（行数 >= 5 但前端零命中的字面量）')
    print('=' * 96)
    if suspicious:
        for t, name, n in suspicious:
            print(f'  type={t} ({name})  {n} 行')
        print()
        print('  ⚠️ 注意：**零字面量命中不等于零实现**。前三轮的教训是：')
        print('     实际代码常用「变量分派」(const t=rec.type; if(t===11)) 或链式或，')
        print('     而这些**能被上面的正则捕到**。真正捕不到的是「整行不在 js 里」。')
        print('     ⇒ 逐个查这几种可能：① 是否由别的出口统一处理（如 actionFor）')
        print('                        ② 是否真的没有任何处理')
    else:
        print('  ✅ 无「行数多但零命中」的 type')
    print()
    print('注：`type=None` 的 358 行是纯拖动参数行（无 action_trigger），不参与分派。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
