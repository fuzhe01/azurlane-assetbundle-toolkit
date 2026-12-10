"""决定性只读判据：区分「产品出口」与「测试专用出口」。

## 关键洞察
如果出口名带 Test/Dbg 且只在测试脚本里被读写，那 undefined 是**正确的**
（没触发测试就 undefined），就像 __l2AccumBase 只在 mode===1 才有。

判据：
  ① 每个出口在源码里有几个**写入点**（window.X=...），几个**读取点**
  ② 写入点的上下文：是否在 `if(typeof __l2XXXTest...)` 之类的测试守卫里
  ③ 读取点来自哪里：产品代码 or scripts/diag/probes/*

如果某出口**只有测试探针读、产品代码从不读** ⇒ 它是测试出口，undefined 正常。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
idx_lines = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
                    encoding='utf-8', errors='replace').read().split('\n')
idx_text = '\n'.join(idx_lines)

targets = ['__l2ClickCdState', '__l2ApplyDownTarget', '__l2Type3HoldTest',
           '__l2TJBridge', '__l2T3Dbg', '__l2ActionListState',
           '__l2XiaqiMoves', '__l2ApplyStopDrag']

# 汇总所有 probe/产品代码对这些出口的引用
refs = {t: [] for t in targets}
for base, dirs, files in os.walk(ROOT):
    rel = os.path.relpath(base, ROOT)
    if any(x in rel for x in ['.git', 'node_modules', '.diag', 'cleanup']):
        continue
    for fn in files:
        if not fn.endswith(('.js', '.py', '.html')):
            continue
        p = os.path.join(base, fn)
        try:
            txt = io.open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for t in targets:
            n = txt.count(t)
            if n and 'index.html' not in fn:
                refs[t].append((os.path.relpath(p, ROOT), n))

for t in targets:
    print('=' * 82)
    print(t)
    # 定义点
    defs = []
    for i, l in enumerate(idx_lines, 1):
        if re.search(r'window\.' + t + r'\s*=', l) and \
           not l.strip().startswith(('*', '//', '/*')):
            defs.append((i, l.strip()[:70]))
    print('  定义点 %d: %s' % (len(defs), defs[:3]))
    # 谁在读
    external = refs[t]
    probes = [x for x in external if 'probe' in x[0].lower() or 'diag' in x[0].lower()
              or 'selftest' in x[0].lower()]
    product = [x for x in external if x not in probes and 'index.html' not in x[0]]
    print('  外部引用（探针/诊断）: %s' % probes[:5])
    print('  外部引用（产品/文档）: %s' % product[:5])
    if external:
        print('  ⇒ 有外部引用，需看用途')
    else:
        print('  ⇒ 无任何外部读取 ⇒ 纯内部/测试出口')