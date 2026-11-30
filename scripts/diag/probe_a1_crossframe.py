#!/usr/bin/env python3
"""A1 最终判据：多次触发 listener（跨帧），看 touch_drag26 能否累加并保持。

这是「电视只 2 档 vs SIREN 3 档可循环」的核心验证：
  · 若跨帧累加正常 → patch 点只在「点击路径没广播 listener」
  · 若跨帧被压回 0 → 还有别的每帧写入者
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
                          win=(1400, 1000), tag='a1j')
time.sleep(8)

VAL = ("(()=>{try{const m=window.__l2ModelRef();const c=m.internalModel.coreModel;"
       "const i=c.getParameterIndex('%s');"
       "return i>=0?String(c.getParameterValueByIndex(i)):'NOIDX'}catch(e){return 'ERR'}})()")
PINS = "(()=>{try{return JSON.stringify((window.__actionStatePinsByModel||{})['feiteliekaer_4']||{})}catch(e){return 'ERR'}})()"
APPLY = "(()=>{try{return String(window.__l2ListenerApply(2,{draw:'%s'}))}catch(e){return 'ERR '+e}})()"


def v(p):
    return pg.ev(VAL % p)


print('初始: 26=%s 27=%s pins=%s' % (v('touch_drag26'), v('touch_drag27'), pg.ev(PINS)))
print('\n--- 跨帧连点 TouchDrag23 六次（每次间隔 1.5s）---')
for i in range(6):
    r = pg.ev(APPLY % 'TouchDrag23')
    time.sleep(1.5)
    print('  第%d次 ret=%s → 26=%s 27=%s pins=%s'
          % (i + 1, r, v('touch_drag26'), v('touch_drag27'), pg.ev(PINS)))

print('\n--- 再点 TouchDrag24 两次 ---')
for i in range(2):
    pg.ev(APPLY % 'TouchDrag24')
    time.sleep(1.5)
    print('  第%d次 → 26=%s 27=%s' % (i + 1, v('touch_drag26'), v('touch_drag27')))
