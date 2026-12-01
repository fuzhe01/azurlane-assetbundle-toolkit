#!/usr/bin/env python3
"""③-3 判据：fadeOut 归零（对齐 SIREN patches.js:83-94）。

阳性：motion 对象的 objOut = 0，objIn 保持烘焙值（非0）
阴性：__l2FadeOutKeep=1 → objOut 回到烘焙值（与 metaOut 相同）

判据读载荷（motion 对象真实 getFadeOutTime），不读 meta/标签。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1100, 800), tag='fov')
time.sleep(13)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

FADE = "String(JSON.stringify(window.__l2MotionFade||{}))"

checks = {}
# 阳性：默认（fadeOut=0）
pg.ev("window.__l2FadeOutKeep=0")
pg.ev("window.__l2play && window.__l2play('touch_idle1')")
time.sleep(1.5)
d1 = json.loads(pg.ev(FADE) or '{}')
e1 = d1.get('touch_idle1') or {}
print('阳性 touch_idle1:', json.dumps(e1, ensure_ascii=False))
checks['objOut = 0（fadeOut 归零）'] = (e1.get('objOut') == 0)
checks['objIn 保持烘焙值(非0)'] = (isinstance(e1.get('objIn'), (int, float)) and e1['objIn'] > 0)
checks['烘焙值确实是 0.5（对照）'] = (e1.get('metaOut') == 0.5)

# 阴性：保留烘焙值 —— 必须让 createMotion 重新执行，用 URL 参数在首帧前设开关
pg.ev("try{localStorage.setItem('__l2FadeOutKeep','1')}catch(e){}")
pg.cmd('Page.enable')
pg.cmd('Page.navigate', {'url':'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&fadeoutkeep=1'})
time.sleep(13)
pg.ev("window.__l2FadeOutKeep=1")
pg.ev("window.__l2play && window.__l2play('touch_idle1')")
time.sleep(1.5)
d2 = json.loads(pg.ev(FADE) or '{}')
e2 = d2.get('touch_idle1') or {}
print('阴性 touch_idle1:', json.dumps(e2, ensure_ascii=False))
checks['关开关后 objOut 回到烘焙值'] = (e2.get('objOut') == 0.5)
pg.ev("window.__l2FadeOutKeep=0")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)