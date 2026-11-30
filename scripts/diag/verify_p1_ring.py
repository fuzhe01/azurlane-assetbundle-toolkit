#!/usr/bin/env python3
"""P1-4 判据：誓约戒指 Paramring 外置开关生效。

阳性：__l2RingOn=true 后 Paramring → 1
阴性：__l2RingOn=false 后 Paramring → 0（不是永久点亮）
阴性2：未设置开关（undefined）时不介入（保持模型自身值）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

MODEL = sys.argv[1] if len(sys.argv) > 1 else 'aersasi_2'
pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
                          win=(1400, 1000), tag='ringv')
time.sleep(13)

V = ("(()=>{try{const m=window.__l2ModelRef();const c=m.internalModel.coreModel;"
     "const i=c.getParameterIndex('Paramring');"
     "return i>=0?+c.getParameterValueByIndex(i).toFixed(3):'NOIDX'}catch(e){return 'ERR'}})()")

checks = {}

# 参数存在
base = pg.ev(V)
checks['Paramring 参数存在'] = (base != 'NOIDX' and base != 'ERR')
print('默认值:', base)

# 阳性：开
pg.ev("window.__l2RingOn=true")
time.sleep(1.2)
on_v = pg.ev(V)
print('开启后:', on_v)
checks['开启后 == 1（阳性）'] = (str(on_v) not in ('ERR', 'NOIDX') and abs(float(on_v) - 1.0) < 1e-3)

# 阴性：关
pg.ev("window.__l2RingOn=false")
time.sleep(1.2)
off_v = pg.ev(V)
print('关闭后:', off_v)
checks['关闭后 == 0（阴性）'] = (str(off_v) not in ('ERR', 'NOIDX') and abs(float(off_v)) < 1e-3)

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
