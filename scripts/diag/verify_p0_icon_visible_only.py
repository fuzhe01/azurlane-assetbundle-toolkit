#!/usr/bin/env python3
"""P0 判据：提示图标只画可见区，出屏区不画（不钳到边缘）。

阳性：画布内的可见区应有图标，坐标落在 [0, 画布宽高] 内
阴性：出屏区（如 TouchDrag23，顶点 y≈700 画布外）必须 display:none，不得出现在边缘
对照：可见数应远小于挂载总数（出屏区占多数）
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
                          win=(1400, 1000), tag='p0v')
time.sleep(14)

INFO = """
(()=>{try{
  const h=document.getElementById('l2icons');
  if(!h) return JSON.stringify({err:'no host'});
  const c=document.querySelector('#l2wrap canvas');
  const cw=c?c.clientWidth:0, ch=c?c.clientHeight:0;
  const all=Array.from(h.children).map(e=>({
    d:e.dataset.draw,
    shown:e.style.display!=='none',
    x:parseFloat(e.style.left)||0,
    y:parseFloat(e.style.top)||0
  }));
  return JSON.stringify({cw,ch,total:all.length,all:all});
}catch(e){return JSON.stringify({err:String(e)})}})()
"""

d = json.loads(pg.ev(INFO))
if d.get('err'):
    print('ERR:', d['err']); sys.exit(1)

cw, ch, total = d['cw'], d['ch'], d['total']
shown = [x for x in d['all'] if x['shown']]
hidden = [x for x in d['all'] if not x['shown']]

print('画布: %dx%d   挂载: %d   可见: %d   隐藏: %d' % (cw, ch, total, len(shown), len(hidden)))
print('\n可见图标:')
for x in shown[:10]:
    print('  %-14s (%d, %d)' % (x['d'], x['x'], x['y']))

checks = {}
# ① 有可见图标（不是全灭）
checks['有可见图标'] = len(shown) > 0
# ② 可见坐标都在画布内（关键：不再钳到 24px 边缘）
out_of_canvas = [x for x in shown if not (0 <= x['x'] <= cw and 0 <= x['y'] <= ch)]
checks['可见坐标全在画布内'] = len(out_of_canvas) == 0
# ③ 阴性：出屏区被隐藏 ⇒ 隐藏数应占多数
checks['隐藏数 > 可见数（出屏区占多数）'] = len(hidden) > len(shown)
# ④ 阴性：没有图标停在边缘 24px（旧 bug 的特征）
edge_stuck = [x for x in shown if abs(x['x'] - 24) < 1 and abs(x['y'] - 24) < 1]
checks['无图标卡在左上 24px'] = len(edge_stuck) == 0

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
if out_of_canvas:
    print('  越界样例:', out_of_canvas[:3])
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
