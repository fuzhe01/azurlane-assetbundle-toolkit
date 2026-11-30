#!/usr/bin/env python3
"""P3-2 判据：下棋小游戏 type15/16（suweiaitongmeng_3）。

判据（读载荷）：
  阳性：点一格 → 玩家 +1 落子 + AI -1 应手（棋盘状态变化）
  阴性：1s 限频内再点无效（棋盘不变）
  开关：__l2Xiaqi=false 时不落子
"""
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=suweiaitongmeng_3',
                          win=(800, 600), tag='xqv')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

BOARD = """(()=>{try{const t=window.__l2DragTarget||{};
  return ['a1','a2','a3','b1','b2','b3','c1','c2','c3'].map(n=>(t[n]===undefined?0:t[n])).join(',');
}catch(e){return 'ERR'}})()"""
FIRE = "(()=>{try{return String(window.__l2FireTrigger('TouchDrag14'))}catch(e){return 'ERR'}})()"

checks = {}
# 清空棋盘
pg.ev("(()=>{try{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
      "for(const n of ['a1','a2','a3','b1','b2','b3','c1','c2','c3']) delete window.__l2DragTarget[n];"
      "window.__l2XiaqiLimit=null;return 'cleared'}catch(e){return 'ERR'}})()")
b0 = pg.ev(BOARD)
print('初始棋盘:', b0)
checks['初始棋盘全空'] = (b0 == '0,0,0,0,0,0,0,0,0')

# 阳性
pg.ev(FIRE)
time.sleep(0.6)
b1 = pg.ev(BOARD)
print('点 a1 后:', b1)
cells = b1.split(',')
checks['玩家落 +1'] = any(c == '1' for c in cells)
checks['AI 应手 -1'] = any(c == '-1' for c in cells)

# 阴性：限频内再点
pg.ev(FIRE)
time.sleep(0.4)
b2 = pg.ev(BOARD)
print('限频内再点:', b2)
checks['1s 限频生效'] = (b1 == b2)

# 开关
pg.ev("window.__l2Xiaqi=false")
pg.ev("window.__l2XiaqiLimit=null")
pg.ev(FIRE)
time.sleep(0.4)
b3 = pg.ev(BOARD)
print('关开关后:', b3)
checks['关开关不落子'] = (b2 == b3)
pg.ev("window.__l2Xiaqi=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
