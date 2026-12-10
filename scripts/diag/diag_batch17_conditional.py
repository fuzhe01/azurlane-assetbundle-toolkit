"""只读：判断批17 的 8 个 undefined 出口是否是「条件性定义」。

背景：
  BATCH17_EXIT_SURVEY.md 已澄清 __l2AccumBase 的 undefined 是**正确的**
  （只在 mode===1 分支赋值）。这 8 个出口可能是同类。

判据：
  对每个出口，看它的 window.X= 赋值语句：
    ① 前面是否有 if(...) 条件守卫且条件默认不满足 ⇒ 条件性，undefined 正确
    ② 是否包在 try{} 里且 try 内前有 return/throw ⇒ 真的执行不到，是缺陷
    ③ 是否在另一个函数里（不是 renderLive2D 主流程）⇒ 需要触发才定义
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
s = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
            encoding='utf-8', errors='replace').read()
lines = s.split('\n')

targets = ['__l2ClickCdState', '__l2ApplyDownTarget', '__l2Type3HoldTest',
           '__l2TJBridge', '__l2T3Dbg', '__l2ActionListState', '__l2XiaqiMoves',
           '__l2ApplyStopDrag']

for t in targets:
    print('=' * 80)
    print(t)
    found = []
    for i, l in enumerate(lines, 1):
        # 只找定义（window.X = 或 window.X=），排除注释
        if re.search(r'window\.' + t + r'\s*=', l) and not l.strip().startswith(('*', '//')):
            found.append(i)
    if not found:
        print('  ❌ 源码里没有定义语句')
        continue
    for ln in found:
        print('  定义 L%d: %s' % (ln, lines[ln - 1].strip()[:80]))
        # 往前 15 行找最近的 if / try / return
        ctx = lines[max(0, ln - 16):ln]
        guards = []
        for j, cl in enumerate(ctx):
            cc = cl.strip()
            if cc.startswith(('*', '//', '/*')):
                continue
            if re.search(r'^\s*if\s*\(', cl):
                guards.append('L%d if: %s' % (max(0, ln - 16) + j + 1, cc[:60]))
            if re.search(r'^\s*return\b', cl):
                guards.append('L%d return: %s' % (max(0, ln - 16) + j + 1, cc[:60]))
        for g in guards[-4:]:
            print('     ', g)