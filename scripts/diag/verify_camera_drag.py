#!/usr/bin/env python3
"""ougen_8 相机拖拽判据（对照 SIREN：MoveCamera 拖动画面）。

阳性：在 canvas 中心按下横移 → MoveCamera 值连续变化
阴性：__l2CameraDragOn=false 时不接管，值不变
注意：必须用 canvas 的真实 rect 算中心点，不能硬编码坐标
      （页面左侧有面板，硬编码 (380,280) 会点到 SELECT，onDown 根本不触发）
"""
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1100, 800), tag='camverify')
time.sleep(12)

RECT = """(function(){try{
  var c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  var r=c.getBoundingClientRect();
  return JSON.stringify({x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2)});
}catch(e){return 'ERR'}})()"""
import json
p = json.loads(pg.ev(RECT))
cx, cy = p['x'], p['y']
print('canvas 中心:', (cx, cy))

V = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
     "const i=c.getParameterIndex('MoveCamera');"
     "return i>=0?+c.getParameterValueByIndex(i).toFixed(3):'NO'}catch(e){return 'ERR'}})()")


def drag(x0, x1):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x0, 'y': cy, 'button': 'left', 'clickCount': 1})
    time.sleep(0.2)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseMoved', 'x': x1, 'y': cy, 'button': 'left'})
    time.sleep(0.45)
    mid = pg.ev(V)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x1, 'y': cy, 'button': 'left', 'clickCount': 1})
    time.sleep(0.5)
    return mid


checks = {}
# 阳性
b = pg.ev(V)
m = drag(cx, cx + 110)
a = pg.ev(V)
print('阳性: %s -> %s -> %s' % (b, m, a))
checks['阳性：拖动后 MoveCamera 变化'] = b != m
checks['配置识别正确'] = pg.ev(
    "String((window.__l2CamCfgDbg||{}).param)") == 'MoveCamera'

# 阴性
pg.ev('window.__l2CameraDragOn=false')
b2 = pg.ev(V)
m2 = drag(cx, cx + 140)
print('阴性(关开关): %s -> %s' % (b2, m2))
checks['阴性：关开关后不变'] = b2 == m2
pg.ev('window.__l2CameraDragOn=true')

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
