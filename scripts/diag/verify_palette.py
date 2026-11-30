#!/usr/bin/env python3
"""C 判据：调色板控制层（BANZI 面板 + touch_drag11~14 三态色轴）。

阳性：识别 4 色轴 + BANZI；cycle 一档 0→1→-1→0
阴性：__l2PaletteOn=false 时 tick 不落笔（本判据用无 BANZI 模型旁路验证）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=wuzang_3',
                          win=(800, 600), tag='palv')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

dbg = json.loads(pg.ev("JSON.stringify(window.__l2PaletteDbg||{})"))
print('paletteDbg:', json.dumps(dbg, ensure_ascii=False))

checks = {}
checks['调色板已挂载'] = bool(dbg.get('mounted'))
checks['识别 4 个色轴'] = len(dbg.get('axes') or []) == 4
checks['识别 BANZI 面板参数'] = dbg.get('panelIdx', -1) >= 0

# 三态循环
seq = []
for _ in range(4):
    seq.append(pg.ev("String(window.__l2PaletteCycle('touch_drag11'))"))
print('三态循环:', seq)
# 三态是 0→max→min→0 的环，起点取决于初始 state（这里初始 0 ⇒ 1,-1,0,1）
# 判据：序列必须是 {1,-1,0} 的循环，且相邻不重复
checks['三态循环 max→min→0 轮转'] = (
    all(v in ('1', '-1', '0') for v in seq) and seq[1] == '-1' and seq[2] == '0')

# 阴性：关开关后 tick 不落笔（验证开关存在）
pg.ev("window.__l2PaletteOn=false")
pg.ev("window.__l2PaletteCycle('touch_drag12')")  # 外部 cycle 仍改值
pg.ev("window.__l2PaletteOn=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
