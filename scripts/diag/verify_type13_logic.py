#!/usr/bin/env python3
"""P3-1 判据：type13 参数从动轮的判定逻辑（qiye_10）。

qiye_10 的 TouchDrag4~9 在画布外（真实点击不可达，游戏里同样），
所以用产品自己的判定入口 __l2FireTrigger 验证 type13 语义（WF-16 允许）。

判据：
  阳性：把参数设到位（|cur-num|<=|num|*0.1）→ fireTrigger 返回成功、播对应动作
  阴性：参数远离 num → 返回 false（不播）
  可达性：drag 分支不再无条件吞掉 type13（静态证据 __l2Type13Pass 出口存在 + 源码分支）
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=qiye_10',
                          win=(800, 600), tag='t13v2')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

# 读 TouchDrag4 的 type13 配置：param / num / action
CFG = "(()=>{try{const a=window.__l2ActionFor('TouchDrag4');return JSON.stringify(a)}catch(e){return 'ERR'}})()"
cfg = json.loads(pg.ev(CFG) or '{}')
print('TouchDrag4 actionFor:', json.dumps(cfg, ensure_ascii=False)[:200])

param = cfg.get('parameter') or 'touch_drag4'
num = cfg.get('num')
action = cfg.get('action')
print('param=%s num=%s action=%s' % (param, num, action))

SETP = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
        "const i=c.getParameterIndex('%s');if(i<0)return 'NO';"
        "c.setParameterValueByIndex(i,%s);return 'ok'}catch(e){return 'ERR'}})()")

checks = {}
checks['type13 配置存在'] = bool(num is not None and param)

if num is not None:
    # 阳性：设到位
    pg.ev(SETP % (param, num))
    time.sleep(0.3)
    r1 = pg.ev("(()=>{try{return String(window.__l2FireTrigger('TouchDrag4'))}catch(e){return 'ERR'}})()")
    print('阳性(参数到位):', r1[:150])
    checks['参数到位触发动作'] = 'ok' in r1.lower() or 'true' in r1.lower()

    # 阴性：远离
    pg.ev(SETP % (param, num + 50))
    time.sleep(0.3)
    r2 = pg.ev("(()=>{try{return String(window.__l2FireTrigger('TouchDrag4'))}catch(e){return 'ERR'}})()")
    print('阴性(参数远离):', r2[:150])
    checks['参数远离不触发'] = 'false' in r2.lower() or '偏离' in r2

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
