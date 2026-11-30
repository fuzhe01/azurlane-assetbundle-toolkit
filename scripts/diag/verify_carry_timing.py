#!/usr/bin/env python3
"""D 判据：carry 落账时机（对齐 SIREN trackMotionStart）。

阳性：播非 idle 动作 A → 用动作 B 顶替 → __l2CarryPreempt 递增
阴性：待机之间切换（idle→idle）不触发 preempt（循环动作不结算）
"""
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(800, 600), tag='carryv')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

GROUP = "(()=>{try{return String(window.__l2ModelRef().internalModel.motionManager.state.currentGroup)}catch(e){return 'ERR'}})()"
PREEMPT = "String(window.__l2CarryPreempt||0)"

checks = {}
# 阳性：非 idle 动作互相顶替
# 先稳定到 idle
pg.ev("window.__l2play && window.__l2play('idle')")
time.sleep(0.8)
pg.ev("window.__l2CarryPreempt=0")
# 播非 idle 动作，轮询确认真的进入了播放
pg.ev("window.__l2play && window.__l2play('touch_idle1')")
g1 = ''
for _ in range(10):
    time.sleep(0.3)
    g1 = pg.ev(GROUP)
    if g1 == 'touch_idle1':
        break
print('阳性: 播后 group=%s' % g1)
pg.ev("window.__l2play && window.__l2play('touch_idle2')")
time.sleep(0.6)
p1 = pg.ev(PREEMPT)
print('     顶替后 preempt=%s' % p1)
checks['非 idle 顶替触发 carry 结算'] = (g1 == 'touch_idle1' and int(p1 or 0) >= 1)

# 阴性：先让模型稳定在 idle（此时会结算上一个非 idle 动作，属正确行为），
# 重置计数后再做 idle→idle 切换，才验证「循环动作不结算」
pg.ev("window.__l2play && window.__l2play('idle')")
time.sleep(0.8)
print('稳定到 idle 后 group:', pg.ev(GROUP))
pg.ev("window.__l2CarryPreempt=0")          # 稳定后再重置
pg.ev("window.__l2play && window.__l2play('idle1')")
time.sleep(0.6)
p2 = pg.ev(PREEMPT)
print('阴性(idle→idle): preempt=%s' % p2)
checks['idle 切换不触发 preempt'] = (int(p2 or 0) == 0)

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
