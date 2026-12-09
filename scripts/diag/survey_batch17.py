"""批17 差距盘点：14 项各自在项目里的实现状态 + 真源对照。

## 为什么先盘点再实现
```
盲目实现 14 项的风险：
  · 可能已经实现过（重复造轮子 —— 本会话已犯两次：
    _segValueAt 重写了 l2d_motion 的 _l2SampleCurve、
    readPalette 说"页面没有"实则 l2d_ambient 早有）
  · 可能部分实现（需要补而不是重写）
⇒ 先盘点，再决定写什么
```

## 判据
```
FOUND   代码里有明确实现（贴文件:行号）
PARTIAL 有相关代码但不确定完整
MISSING 完全没有
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SRC = os.path.join(ROOT, 'gallery_src')

# 14 项：编号 / 名称 / 真源常量 / 搜索模式
ITEMS = [
    ('D4',  '吸附',            'DRAG_MOVE_DOWN_UP 附近',           [r'snap', r'吸附']),
    ('D18', '点击 30px',       'DRAG_CLICK_RANGE=11',              [r'CLICK_RADIUS', r'clickRadius', r'30px']),
    ('D19', 'type3 按住',      'DRAG_DOWN_ACTION=3',               [r'type\s*==\?*\s*3', r'_type3', r't3Hold']),
    ('D20', 'type8 充能',      'DRAG_DOWN_TOUCH=8',                [r'type\s*==\?*\s*8', r'type8', r'DOWN_TOUCH']),
    ('D21', 'const_fit',       'curve_nature',                     [r'const_fit', r'constFit']),
    ('D24', 'type13',          'DRAG_WITH_PARAMETER_MOVE=13',      [r'type\s*==\?*\s*13', r'type13']),
    ('D25', 'type14',          'DRAG_MOVE_DOWN_UP=14',             [r'type\s*==\?*\s*14', r'type14']),
    ('D26', '下棋',            'DRAG_GAME_XIAQI=15',               [r'xiaqi', r'XIAQI', r'下棋']),
    ('D30', 'listener 链',     'DRAG_LISTENER_EVENT=7',            [r'listener', r'listenerType']),
    ('D31', '11 步顺序',       'stepSeq / 状态机',                 [r'stepSeq', r'11\s*步', r'step_seq']),
    ('D27', '边沿检测',        'onAction 边沿',                    [r'edge', r'边沿', r'prevState']),
    ('D32', '随机选',          'action_list 随机',                 [r'random', r'Math\.random', r'随机']),
    ('D33', 'stopDrag',        'live2ddrag.lua:256',               [r'stopDrag']),
    ('D35', 'idle 门控',       'idleSet.has(g) → enable=null',     [r'idleSet', r'idleGate', r'idle 门控']),
    ('L1',  '构图',            'S1-S4 取景公式',                   [r'computeFraming', r'LIVE2D_UI_WIDTH']),
]

print('=' * 78)
print('批 17 差距盘点（%d 项）' % len(ITEMS))
print('=' * 78)

files = sorted(f for f in os.listdir(SRC) if f.startswith('l2d_') and f.endswith('.js'))
files.append('index.html')
contents = {}
for f in files:
    p = os.path.join(SRC, f)
    if os.path.isfile(p):
        contents[f] = io.open(p, encoding='utf-8', errors='replace').read()

results = {}
for code, name, src, pats in ITEMS:
    hits = []
    for f, txt in contents.items():
        lines = txt.split('\n')
        for i, ln in enumerate(lines, 1):
            for pat in pats:
                if re.search(pat, ln):
                    hits.append((f, i, ln.strip()[:88]))
                    break
    # 去重
    seen = set()
    uniq = []
    for h in hits:
        k = (h[0], h[1])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(h)

    status = 'MISSING' if not uniq else ('FOUND' if len(uniq) >= 3 else 'PARTIAL')
    results[code] = {'name': name, 'src': src, 'status': status, 'hits': uniq[:6]}
    print()
    print('[%s] %s   （真源: %s）  → %s（%d 处）'
          % (code, name, src, status, len(uniq)))
    for f, i, ln in uniq[:4]:
        print('    %-22s L%-5d %s' % (f, i, ln))

print()
print('=' * 78)
print('汇总')
print('=' * 78)
for st in ('FOUND', 'PARTIAL', 'MISSING'):
    lst = [k for k, v in results.items() if v['status'] == st]
    print('  %-8s %2d 项: %s' % (st, len(lst), ', '.join(lst)))