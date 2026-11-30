#!/usr/bin/env python3
"""缺口①端到端验收：逐动作转场时长确实设进 motion 对象（不是只读 meta 标签）。

判据（按 AGENTS.md 第 6.5 条：读返回值、阳性+阴性对照）：
  ① 阳性：加载 ougen_8 后 __l2MotionFade 里 idle 的 objIn == metaIn == 0.5（真值进了对象）
  ② 阳性：touch_idle21 播放后 objIn == 0.25（新条目 0.25s）
  ③ 阴性：CubismMotion._fadeInSeconds 初值是 -1；若没设值 objIn 会是 -1/null
          ⇒ objIn 必须等于 metaIn 且 >=0，证明"定义处接线、真值生效"
用法：py -3 scripts/diag/verify_motion_fades.py [--model ougen_8]
"""
import argparse
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8791/gallery_v2')

ap = argparse.ArgumentParser()
ap.add_argument('--model', default='ougen_8')
a = ap.parse_args()

pg = cdp_helper.open_page(BASE + '?ship=' + a.model, win=(1400, 1000), tag='fade')
time.sleep(6)  # 等模型+idle 加载（createMotion 触发出口）

raw = pg.ev("JSON.stringify(window.__l2MotionFade||{})")
try:
    m = json.loads(raw)
except Exception:
    m = {}
print('__l2MotionFade:', json.dumps(m, ensure_ascii=False)[:800])

# ① idle 阳性
idle = m.get('idle') or {}
checks = {}
checks['idle 有出口值'] = bool(idle)
checks['idle metaIn==0.5'] = idle.get('metaIn') == 0.5
checks['idle objIn==metaIn（真值进对象）'] = (idle.get('objIn') == idle.get('metaIn')) and idle.get('objIn') is not None
checks['idle objIn>=0（非-1初值）'] = isinstance(idle.get('objIn'), (int, float)) and idle['objIn'] >= 0

# ② 播放 touch_idle21（若存在）
has21 = pg.ev("(()=>{try{return typeof window.__l2play==='function'?1:0}catch(e){return 0}})()")
if str(has21) == '1':
    pg.ev("window.__l2play('touch_idle21')")
    time.sleep(2)
    m2 = json.loads(pg.ev("JSON.stringify(window.__l2MotionFade||{})") or '{}')
    t21 = m2.get('touch_idle21') or {}
    print('touch_idle21:', json.dumps(t21, ensure_ascii=False))
    checks['touch_idle21 objIn==0.25'] = t21.get('objIn') == 0.25
else:
    print('__l2Play 出口不可用，跳过 touch_idle21 判据')

for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
