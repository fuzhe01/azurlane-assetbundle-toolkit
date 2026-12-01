#!/usr/bin/env python3
"""③-2 判据：同点多机器并行 startDrag（对齐 SIREN orchestrator.js:148-154）。

在 5 个已知有多-drag行的模型里自动扫描，找一个"画布内可命中的多行区"来验证：
  阳性：按下拖动 → __l2DragMachines >= 2，且 __l2MultiDragApplied > 0（副参数被写）
  阴性：__l2MultiDragOff=1 → __l2MultiDragApplied 不增

已知多行区（数据实测）：
  aerbien_3/touchdrag9(4) ankeleleiqi_3/touchdrag2,4(2) dewenjun_2/touchdrag11(4)
  feiteliekaer_3/touchdrag8(2) qiershazhi_2/touchidle2(2)
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

CANDIDATES = [
    ('aerbien_3', 'touchdrag9'),
    ('dewenjun_2', 'touchdrag11'),
    ('ankeleiqi_3', 'touchdrag2'),
    ('ankeleiqi_3', 'touchdrag4'),
    ('feiteliekaer_3', 'touchdrag8'),
    ('qiershazhi_2', 'touchidle2'),
]

SCAN = r"""
(function(target){
  try{
    var fn=window.__l2LocalHitAll;
    var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
    if(!cv||!fn) return JSON.stringify({err:'NO_FN'});
    var r=cv.getBoundingClientRect();
    var t=String(target).toLowerCase();
    for(var yy=0.03;yy<0.98;yy+=0.03)for(var xx=0.03;xx<0.98;xx+=0.03){
      var res=fn(r.x+r.width*xx, r.y+r.height*yy);
      if(res&&res.length)for(var i=0;i<res.length;i++){
        if(String(res[i].name||'').toLowerCase()===t){
          return JSON.stringify({x:Math.round(r.x+r.width*xx), y:Math.round(r.y+r.height*yy)});
        }
      }
    }
    return JSON.stringify({miss:true});
  }catch(e){return JSON.stringify({err:String(e)});}
})(%(t)s)
"""

TGT = ("(()=>{try{const t=window.__l2DragTarget||{};"
       "const o={};for(const k in t)if(/touch_drag/i.test(k))o[k]=+t[k].toFixed(3);"
       "return JSON.stringify(o)}catch(e){return '{}'}})()")


def point_for(model, draw):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + model,
                              win=(1100, 800), tag='md_' + model[:8])
    time.sleep(12)
    if pg.ev('String(window.__l2ShipParamOk)') != 'true':
        print('  %s 未就绪' % model)
        return None, None
    r = json.loads(pg.ev(SCAN % {'t': json.dumps(draw)}))
    if r.get('x') is not None:
        return pg, r
    return pg, None


found = None
for model, draw in CANDIDATES:
    print('试 %s / %s ...' % (model, draw))
    pg, pos = point_for(model, draw)
    if pos:
        print('  命中点:', pos)
        found = (pg, model, draw, pos)
        break

if not found:
    print('\n所有候选模型的多行区都不在画布内 ⇒ 无法用坐标验证')
    print('改用纯载荷判据：检查 dragDown.cfgs 建立情况（需拖动任意 drag 区）')
    sys.exit(2)

pg, model, draw, pos = found
x, y = pos['x'], pos['y']
checks = {}


def drag(dx):
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.15)
    for k in range(1, 5):
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved',
                                            'x': x + dx * k // 4, 'y': y, 'button': 'left'})
        time.sleep(0.09)
    mach = pg.ev("String(window.__l2DragMachines)")
    applied = pg.ev("String(window.__l2MultiDragApplied)")
    tg = pg.ev(TGT)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                                        'x': x + dx, 'y': y, 'button': 'left', 'clickCount': 1})
    time.sleep(0.3)
    return mach, applied, tg


# 阳性
pg.ev("window.__l2MultiDragOff=0; window.__l2MultiDragApplied=0")
time.sleep(0.3)
m1, a1, t1 = drag(90)
print('阳性: machines=%s applied=%s targets=%s' % (m1, a1, str(t1)[:200]))
checks['识别到多机(>=2)'] = (m1 not in ('undefined', 'null') and int(m1 or 0) >= 2)
checks['副参数被驱动(applied>0)'] = (a1 not in ('undefined', 'null') and int(a1 or 0) > 0)

# 阴性
pg.ev("window.__l2MultiDragOff=1; window.__l2MultiDragApplied=0")
time.sleep(0.3)
m2, a2, t2 = drag(90)
print('阴性(关): machines=%s applied=%s' % (m2, a2))
checks['关闭后 applied 不增'] = (str(a2) in ('0', 'undefined', 'null'))
pg.ev("window.__l2MultiDragOff=0")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)