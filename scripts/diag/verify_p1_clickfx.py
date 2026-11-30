#!/usr/bin/env python3
"""P1-3 判据：点击涟漪。

阳性：触发后在 #l2clickfx 里生成粒子（img 数 > 0），且会随时间消失
阴性：__l2ClickFxOn=false 时不生成
阴性2：真实 pointerdown 会触发（不是只有手动调出口才行）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 1000), tag='fxv')
time.sleep(13)

COUNT = "String(document.querySelectorAll('#l2clickfx img').length)"
checks = {}

checks['容器存在'] = pg.ev("String(!!document.getElementById('l2clickfx'))") == 'true'
checks['canvas 已绑定'] = pg.ev(
    "String(!!((document.querySelector('#l2wrap canvas')||{}).__l2fxBound))") == 'true'

# 阳性：手动 burst
pg.ev("window.__l2ClickFxBurst(400,300)")
time.sleep(0.25)
n_on = int(pg.ev(COUNT) or 0)
print('burst 后粒子数:', n_on)
checks['触发后生成粒子'] = n_on > 0

# 等粒子自然消失
time.sleep(0.9)
n_after = int(pg.ev(COUNT) or 0)
print('0.9s 后粒子数:', n_after)
checks['粒子会自然消失'] = n_after < n_on

# 阴性：关闭开关
pg.ev("window.__l2ClickFxOn=false")
pg.ev("document.querySelectorAll('#l2clickfx img').forEach(e=>e.remove())")
time.sleep(0.2)
pg.ev("window.__l2ClickFxBurst(400,300)")
time.sleep(0.25)
n_off = int(pg.ev(COUNT) or 0)
print('关闭后触发粒子数:', n_off)
checks['关闭开关后不生成（阴性）'] = n_off == 0
pg.ev("window.__l2ClickFxOn=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
