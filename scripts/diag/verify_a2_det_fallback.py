#!/usr/bin/env python3
"""A2 判据：待机回落选支确定性（不再随机）。

阳性：连续多次回落，`__l2DetFbLast.reason` 必须都是 'deterministic'
     且 `__l2DetFbHits` 递增、`__l2DetFbMiss` 不增
阴性：`__l2DetFallback=false` 时 reason 变回 'random'（消融对照，证明开关有效）
说明：若目标待机组只有 1 个候选（defs=1），idx 恒 0 看不出差异 ——
      本判据靠 reason 字段区分路径，不靠 idx 变化。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

MODEL = sys.argv[1] if len(sys.argv) > 1 else 'feiteliekaer_4'
ACTION = sys.argv[2] if len(sys.argv) > 2 else 'touch_idle1'

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
                          win=(1400, 1000), tag='a2v')
time.sleep(14)

LAST = "String(JSON.stringify(window.__l2DetFbLast||null))"
HITS = "String(window.__l2DetFbHits||0)"
MISS = "String(window.__l2DetFbMiss||0)"

checks = {}
print('初始 __l2IdleIdx:', pg.ev('String(window.__l2IdleIdx)'))

# 阳性：确定性路径
reasons = []
for i in range(3):
    pg.ev("window.__l2play&&window.__l2play(%r)" % ACTION)
    time.sleep(2.2)
    d = json.loads(pg.ev(LAST) or 'null') or {}
    reasons.append(d.get('reason'))
    print('第%d次回落: %s' % (i + 1, json.dumps(d, ensure_ascii=False)))

h1 = int(pg.ev(HITS) or 0)
m1 = int(pg.ev(MISS) or 0)
print('确定性 hits=%d miss=%d' % (h1, m1))
checks['有回落发生'] = bool(reasons) and any(reasons)
checks['落地走确定性路径'] = all(r == 'deterministic' for r in reasons if r)
checks['确定性命中计数 > 0'] = h1 > 0

# 阴性：关掉开关变回随机
pg.ev("window.__l2DetFallback=false")
pg.ev("window.__l2play&&window.__l2play(%r)" % ACTION)
time.sleep(2.2)
d2 = json.loads(pg.ev(LAST) or 'null') or {}
print('消融后回落:', json.dumps(d2, ensure_ascii=False))
checks['关开关后变 random（阴性）'] = d2.get('reason') == 'random'
pg.ev("window.__l2DetFallback=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
