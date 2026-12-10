"""盘点我方 zones/carried/rings/dots 的可行性与数据源。

## SIREN 权威定义（src/interaction/hints/index.js:316-328）
```
state   = [[pid, +value.toFixed(2)], ...]       来自 runtime.statePids
carried = [[pid, value], ...]                   来自 runtime.carryPids（过滤非默认残留）
rings   = rings.reads()                         环形缓冲，上限 12 条
dots    = [{name, status, bad, mx, my, op}]     交互点采样
```

## 我方现状
```
zones: []   carried: []   rings: []   dots: []      全是空数组占位
我方 state: {total: 867, lit: [...]}   ← 结构与 SIREN 的 [[pid,val]] 不同
```

## 本脚本要回答
```
① 我方有没有等价的 runtime.statePids / carryPids？
② 我方有没有 rings 环形缓冲？
③ 我方有没有交互点采样（dots）？
④ 若都没有 ⇒ 这 4 组是「真未实现」，需要新建
```


## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=== ① 我方等价物搜索 ===')
targets = {
    'statePids（状态参数 id 集合）': [r'statePids', r'stateParams'],
    'carryPids（连续摆位参数）': [r'carryPids', r'carryParams'],
    'rings（环形缓冲/触发链）': [r'rings\b', r'ringBuf', r'tapLog'],
    'dots（交互点采样）': [r'dots\b', r'dotReads', r'interactionHints'],
}
for label, pats in targets.items():
    print()
    print('--- %s ---' % label)
    found = False
    # 🔴 2026-12-10 审核修（P1-7）：原来只判行首（startswith // * /*），
    #   不跟踪块注释状态 ⇒ 块注释正文行被误判为活代码
    #   实测误报：index.html:4957 在 /* ═══ 2026-12-04… */ 块内
    #             l2d_hud_data.js:446/449/452 是 JSDoc 里抄的 SIREN 源码
    def _comment_mask(lines):
        mask = [False] * len(lines)
        inb = False
        for i, l in enumerate(lines):
            t = l.strip()
            if inb:
                mask[i] = True
                if '*/' in t:
                    inb = False
                continue
            if t.startswith('//'):
                mask[i] = True
                continue
            if '/*' in t:
                mask[i] = True
                if '*/' not in t.split('/*', 1)[1]:
                    inb = True
                continue
        return mask

    for pat in pats:
        for f in ['gallery_src/index.html', 'gallery_src/l2d_hud_data.js',
                  'gallery_src/l2d_hud_panel.js']:
            fp = ROOT + '\\' + f.replace('/', '\\')
            try:
                txt = io.open(fp, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            _lines = txt.split('\n')
            _mask = _comment_mask(_lines)
            for m in re.finditer(pat, txt):
                line = txt[:m.start()].count('\n') + 1
                if line - 1 < len(_mask) and _mask[line - 1]:
                    continue          # 跳过块注释/行注释内的命中
                ctx_line = _lines[line - 1].strip()[:80]
                print('  %s:%d  %s' % (f, line, ctx_line))
                found = True
                break
        if found:
            break
    if not found:
        print('  （未找到活代码引用）')

print()
print('=== ② 我方 state 组的实际结构 ===')
print('  （从 l2d_hud_data.js 的 readState 看）')
p = ROOT + r'\gallery_src\l2d_hud_data.js'
src = io.open(p, encoding='utf-8', errors='replace').read()
lines = src.split('\n')
for i, l in enumerate(lines, 1):
    if 'function readState' in l:
        for j in range(i - 1, min(i + 32, len(lines))):
            print('  %4d| %s' % (j + 1, lines[j][:88]))
        break

print()
print('=== ③ 结论 ===')
print('''  我方 state 组返回 {total, lit, ...}，是「状态参数汇总」，
  与 SIREN 的 [[pid, value], ...] 是**不同语义**：
    SIREN state  = 当前状态参数的实时值对
    我方 state   = 状态参数的数量与点亮的 drawable 列表

  ⇒ 不能直接对齐。要么改我方 state 为 SIREN 结构（破坏现有消费方），
    要么把这 4 个占位作为**独立新增组**实现。
''')