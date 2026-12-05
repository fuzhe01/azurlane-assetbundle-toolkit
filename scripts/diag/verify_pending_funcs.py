"""核实 12 个 ❓ 函数的真实状态（读代码，不猜名字）。

## 背景
locate_pending_funcs.py 报了一批「零命中」，但那是**按真源字段名搜**。
本项目大量字段换了名字（nextTriggerTime → _coolUntil、isTriggerAtion → 类似的锁）。
⇒ 必须**读实现**判断语义，不能按名字判有无。

## 本脚本
对每个 ❓ 函数，读它的「我们这边对应实现」的关键片段，输出：
  · 实现是否存在（有真实代码，不是空壳）
  · 关键分支是否覆盖真源语义
由人工（我）据输出判定状态。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(IDX, encoding='utf-8').read()
lines = src.split('\n')


def show(lo, hi, tag):
    print('\n┌─ %s  (L%d-%d)' % (tag, lo, hi))
    for i in range(lo - 1, min(hi, len(lines))):
        t = lines[i].rstrip()
        if t.strip():
            print('│ %-6d %s' % (i + 1, t[:118]))
    print('└─')


def find_one(pat, ctx=0):
    m = re.search(pat, src)
    if not m:
        return None
    return src.count('\n', 0, m.start()) + 1


# ── 1. isActionTriggerAble：冷却 + 单触发 ──
p = find_one(r'const _coolTick\s*=')
if p:
    show(max(1, p - 14), p + 40, 'isActionTriggerAble 对应：冷却 _coolUntil/_coolTick')

# ── 2. isTriggerAtion 等价物（单触发锁）──
for pat, tag in ((r'_triggerAtion|_oneShot|_fired|clickFired', '单触发锁'),
                 (r'pressLock', '按压锁')):
    p = find_one(pat)
    if p:
        show(max(1, p - 6), p + 18, '单触发等价物：%s' % tag)
        break

# ── 3. 点击确认窗 ──
for pat in (r'clickTrigger', r'_confirmWin', r'CLICK_CONFIRM', r'deferMs'):
    p = find_one(pat)
    if p:
        show(max(1, p - 8), p + 22, '点击确认窗：%s' % pat)
        break

# ── 4. prepareTargetValue 等价物 ──
for pat in (r'prepareTarget', r'_pendingTarget', r'__l2PendingTargets', r'prepare'):
    p = find_one(pat)
    if p:
        show(max(1, p - 8), p + 22, 'prepareTargetValue 等价物：%s' % pat)
        break

# ── 5. updateStateData：reset_index_action ──
p = find_one(r'reset_index_action')
if p:
    show(max(1, p - 16), p + 26, 'updateStateData 对应：reset_index_action')

# ── 6. saveData：saveParameterFlag ──
p = find_one(r'_saveDragTargets\s*=')
if p:
    show(max(1, p - 18), p + 30, 'saveData 对应：存档')

# ── 7. updateDrag：拖动落 target ──
p = find_one(r'offsetDragTarget|dragDown\.base|dragDown\.startX')
if p:
    show(max(1, p - 10), p + 26, 'updateDrag 对应：拖动落 target')
