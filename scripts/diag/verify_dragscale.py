#!/usr/bin/env python3
"""③-1 判据：dragScale（拖拽坐标换算，对齐 SIREN camera.js:82 / gestures.js:30）。

判据读载荷（公式出口，不依赖能否点到具体分区）：
  阳性：__l2DragScaleNow() ≈ 1920 / app.screen.width，且 > 1
  阴性：__l2DragScaleOff=1 时 __l2DragScaleNow() 恒 1
  一致性：__l2DragScaleNow() 与 app.screen.width 的乘积 ≈ 1920
"""
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1100, 800), tag='dsv2')
time.sleep(13)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

W = pg.ev("(()=>{try{const c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');return +c.getBoundingClientRect().width.toFixed(2)}catch(e){return -1}})()")
K_on = pg.ev("String(window.__l2DragScaleNow && window.__l2DragScaleNow())")
pg.ev("window.__l2DragScaleOff=1")
K_off = pg.ev("String(window.__l2DragScaleNow && window.__l2DragScaleNow())")
pg.ev("window.__l2DragScaleOff=0")

print('screen.width =', W)
print('dragScale(开) =', K_on)
print('dragScale(关) =', K_off)

checks = {}
try:
    k_on = float(K_on); w = float(W)
    checks['出口存在'] = True
    checks['开启时 > 1（真的在换算）'] = k_on > 1.0
    checks['乘积 ≈ 1920（公式正确）'] = abs(k_on * w - 1920) < 1.0
    print('  %s × %s = %s' % (k_on, w, round(k_on * w, 2)))
except Exception as e:
    checks['出口存在'] = False
    print('  解析失败:', e)

checks['关闭时恒 1（阴性对照）'] = (str(K_off) == '1')

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)