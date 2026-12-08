"""查真源：TouchDrag23/24 点击后到底播什么动作（不是改参数那么简单）。

## 线索
真源 ship_l2d.lua id 40314396/7 的 action_trigger={type:7}，
SKILL §43 说 type:7 是空壳依赖 _listenerTrigger。
但用户实测画面是 1-2-3-1-1-1，说明**有动作在播**。
## 本脚本
在 sharecfg 里找 touch_drag27/26 对应的 action / 状态机配置。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', '.tmp', 'lua', 'CN', 'sharecfg')

print('=== 含 TouchDrag23/24 的真源表 ===')
hits = []
for f in os.listdir(LUA):
    if not f.endswith('.lua'):
        continue
    p = os.path.join(LUA, f)
    try:
        txt = io.open(p, encoding='utf-8', errors='replace').read()
    except Exception:
        continue
    if 'TouchDrag23' in txt and '40314396' in txt:
        hits.append(f)
print(hits[:10])

# 找 id 40314396 / 40314397 的完整定义
p = os.path.join(LUA, 'ship_l2d.lua')
txt = io.open(p, encoding='utf-8', errors='replace').read()
lines = txt.split('\n')
for idx in (40314396, 40314397):
    # 找 pg.base.ship_l2d[idx]
    pat = re.compile(r'pg\.base\.ship_l2d\[%d\]\s*=' % idx)
    start = None
    for i, ln in enumerate(lines):
        if pat.search(ln):
            start = i
            break
    if start is None:
        print(f'{idx}: 未找到'); continue
    print(f'\n=== {idx} 定义 (L{start+1}) ===')
    for ln in lines[start:start+35]:
        print('  ' + ln[:120])
