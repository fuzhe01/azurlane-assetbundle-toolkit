#!/usr/bin/env python3
"""P2-1 判据：连续摆位层（carry）跨动作保留。

阳性：加载 interaction.json 后，对已知有 carry 的 clip 调 l2CarryApply 应写入 > 0 项
阴性：__l2CarryOn=false 时写入 0
数据完整性：interaction.json 的 clips 数与 motion3 文件数一致
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

MODEL = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
CLIP = sys.argv[2] if len(sys.argv) > 2 else 'touch_idle8'

# 数据层判据：interaction.json 的 clips 数与 motion3 文件数
ij = os.path.join(ROOT, 'Output', 'gallery_v2', 'interaction', MODEL + '.interaction.json')
mj = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion')
n_clips = len(json.load(open(ij, encoding='utf-8'))['clips']) if os.path.exists(ij) else 0
n_motion = len([f for f in os.listdir(mj) if f.endswith('.motion3.json')]) if os.path.isdir(mj) else 0
print('interaction clips: %d   motion3 文件: %d' % (n_clips, n_motion))

checks = {}
checks['interaction.json 存在'] = os.path.exists(ij)
checks['clips 数与 motion3 一致'] = (n_clips == n_motion) and n_clips > 0

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
                          win=(1400, 1000), tag='carryv')
time.sleep(14)

# 显式加载目标模型（页面可能默认选了别的皮肤）
print('load:', pg.ev(
    "(async()=>{try{await window.__l2CarryLoad(%r);return JSON.stringify(window.__l2CarryDbg)}"
    "catch(e){return 'ERR '+e}})()" % MODEL))

# 阳性
n_on = int(pg.ev("String(window.__l2CarryApply(%r))" % CLIP) or 0)
print('阳性 apply(%s) → %d 项' % (CLIP, n_on))
checks['阳性：carry 写入 > 0'] = n_on > 0

# 阴性
pg.ev("window.__l2CarryOn=false")
n_off = int(pg.ev("String(window.__l2CarryApply(%r))" % CLIP) or 0)
print('阴性 apply(开关关闭) → %d 项' % n_off)
checks['阴性：关闭后写入 0'] = n_off == 0
pg.ev("window.__l2CarryOn=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
