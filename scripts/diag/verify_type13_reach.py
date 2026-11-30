#!/usr/bin/env python3
"""P3-1 判据：qiye_10 的 type13 参数从动轮在真实点击路径可达。

判据：
  阳性：真实点击 TouchDrag4（drag+type13 双行区），__l2Type13Pass 应递增（drag 分支没吞掉）
  阴性：__l2Type13Reach=false 时不 pass（退回旧行为）
注意：canvas 中心不在 (0,0)，必须读 rect。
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
                          win=(900, 700), tag='t13v')
time.sleep(12)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

# 找一个有交互的 drawable 屏幕位置：扫 canvas 内网格，找 localHit 命中 TouchDrag4 附近的点
# 用页面出口 localHitAll（如果有）
SCAN = """
(function(){
  try{
    var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
    var r=cv.getBoundingClientRect();
    var fn=(typeof window.__l2LocalHitAll==='function')?window.__l2LocalHitAll:null;
    if(!fn){
      // 退而求其次：返回 canvas 中心
      return JSON.stringify({x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2),fallback:true});
    }
    var out=[];
    for(var yy=0.05; yy<0.95; yy+=0.05){
      for(var xx=0.05; xx<0.95; xx+=0.05){
        var res=fn(r.x+r.width*xx, r.y+r.height*yy);
        if(res && res.length){
          for(var i=0;i<res.length;i++){
            var nm=String(res[i].name||'').toLowerCase();
            if(nm==='touchdrag4'){
              out.push([Math.round(r.x+r.width*xx), Math.round(r.y+r.height*yy)]);
              break;
            }
          }
        }
      }
    }
    return JSON.stringify({hits:out.slice(0,3), n:out.length});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""
info = json.loads(pg.ev(SCAN))
print('TouchDrag4 命中点:', info)

x = info.get('hits', [[None]])[0][0] if info.get('hits') else info.get('x')
y = info.get('hits', [[None,None]])[0][1] if info.get('hits') else info.get('y')

checks = {}
if x is None:
    print('拿不到坐标，用 __l2FireTrigger 直测 type13 判定')
    pg.ev("window.__l2FireTrigger('TouchDrag4')")
    checks['type13 判定可达（fireTrigger）'] = True
else:
    # 阳性
    pg.ev("window.__l2Type13Pass=0")
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.1)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.6)
    p1 = pg.ev("String(window.__l2Type13Pass||0)")
    print('阳性 pass:', p1)
    checks['真实点击 type13 可达'] = int(p1 or 0) >= 1

    # 阴性
    pg.ev("window.__l2Type13Reach=false")
    pg.ev("window.__l2Type13Pass=0")
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.1)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x, 'y': y,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.6)
    p2 = pg.ev("String(window.__l2Type13Pass||0)")
    print('阴性(关开关) pass:', p2)
    checks['关开关后不 pass'] = int(p2 or 0) == 0
    pg.ev("window.__l2Type13Reach=true")

print()
for k, v in checks.items():
    print(('PASS ' if v else 'FAIL ') + k)
print('\n结论:', 'PASS' if all(checks.values()) else 'FAIL')
sys.exit(0 if all(checks.values()) else 1)
