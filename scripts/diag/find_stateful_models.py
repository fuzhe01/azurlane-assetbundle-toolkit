"""找 state/carry 非空的模型 + 查 rings 的正确数据源。

## 三个待验证的 0
```
zones  0  ← 依赖 stateParams（__l2GateInfo().state）
carried 0  ← 依赖 carryParams（__l2GateInfo().carry）
rings  0  ← 依赖 __l2ActionListTrace（未定义）
```

## 本脚本
```
① 离线扫 ship_l2d_map.json，找 gated_params / clip_state_carry 非空的模型
  （index.html:5045-5048 的 __l2GateInfo 就是从 chainModel 取这两个）
  但 chainModel 来自 l2d_behavior/<model>.json，不是 ship_l2d_map
⇒ 扫 l2d_behavior 目录
② 查 __l2ActionListTrace 应有的形态（SIREN 的 rings.reads()）
```
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=== ① 扫 l2d_behavior 找 gated_params / clip_state_carry 非空的模型 ===')
beh_dir = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_behavior')
if not os.path.isdir(beh_dir):
    print('  目录不存在:', beh_dir)
    # 试其他位置
    for cand in ['Output/l2d_behavior', 'Output/gallery_v2/l2d_behavior']:
        p = os.path.join(ROOT, cand)
        if os.path.isdir(p):
            beh_dir = p
            print('  改用:', p)
            break
else:
    print('  目录:', beh_dir)

if os.path.isdir(beh_dir):
    files = [f for f in os.listdir(beh_dir) if f.endswith('.json') and f != '_index.json']
    print('  文件数:', len(files))

    hits = []
    for fn in files[:400]:
        try:
            d = json.load(io.open(os.path.join(beh_dir, fn), encoding='utf-8'))
        except Exception:
            continue
        g = d.get('gated_params') or {}
        c = d.get('clip_state_carry') or {}
        s = d.get('state_set_by_group') or {}
        ng = len(g) if isinstance(g, (dict, list)) else 0
        nc = len(c) if isinstance(c, (dict, list)) else 0
        ns = len(s) if isinstance(s, (dict, list)) else 0
        if ng or nc or ns:
            hits.append((fn.replace('.json', ''), ng, nc, ns))

    hits.sort(key=lambda x: -(x[1] + x[2] + x[3]))
    print('  非空模型数:', len(hits))
    for k, ng, nc, ns in hits[:12]:
        print('    %-24s gated=%-3d carry=%-3d stateSet=%-3d' % (k, ng, nc, ns))
    if hits:
        print()
        print('  ⇒ 推荐验证模型:', hits[0][0])

print()
print('=== ② 查 __l2ActionListTrace（rings 的数据源）===')
idx = os.path.join(ROOT, 'gallery_src', 'index.html')
src = io.open(idx, encoding='utf-8', errors='replace').read()
for name in ['__l2ActionListTrace', '__l2ActionListIdx', '__l2ActionListState',
             '__l2TapLog', '__l2RingLog', '__l2TriggerLog']:
    found = []
    for m in __import__('re').finditer(r'window\.' + name + r'\s*=', src):
        line = src[:m.start()].count('\n') + 1
        found.append(line)
    print('  %-24s %s' % (name, ('定义于 L%s' % found) if found else '未定义'))

print()
print('=== ③ SIREN 的 rings.reads() 结构 ===')
ringp = os.path.join(ROOT, '.diag/ref_siren/SIREN-main/src/l2d/fx/ring.js')
if os.path.isfile(ringp):
    t = io.open(ringp, encoding='utf-8', errors='replace').read()
    lines = t.split('\n')
    print('  ring.js 行数:', len(lines))
    import re
    for i, l in enumerate(lines, 1):
        if 'reads' in l:
            print('  L%-5d %s' % (i, l.strip()[:88]))
else:
    print('  ring.js 不存在')