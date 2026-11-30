#!/usr/bin/env python3
"""验证 ougen_8 分屏的驱动源：Param373（idle8 固定构图）vs MoveCamera（TouchDrag20 拖拽）。

判据（读载荷 + 画面）：
  ① idle8 播放时 Param373 是否变 9.42（已知是）
  ② 手动改 Param373（0/5/9.42/15/20）画面变化率 —— 证明它能动分屏
  ③ 真实拖 TouchDrag20 后 MoveCamera 是否变、画面变化率是多少
  ④ 拖分屏位置（Param373=9.42 的线所在 x）时是否有 drag 命中
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 1000), tag='splitdrv')
time.sleep(16)
print('shipOk:', pg.ev('String(window.__l2ShipParamOk)'))

SETP = ("(()=>{try{const m=window.__l2ModelRef();const c=m.internalModel.coreModel;"
        "const i=c.getParameterIndex('%s');if(i<0)return 'NO';"
        "c.setParameterValueByIndex(i,%s);"
        "return String(+c.getParameterValueByIndex(i).toFixed(3))}catch(e){return 'ERR '+e}})()")
VAL = ("(()=>{try{const m=window.__l2ModelRef();const c=m.internalModel.coreModel;"
       "const i=c.getParameterIndex('%s');"
       "return i>=0?+c.getParameterValueByIndex(i).toFixed(3):'NO'}catch(e){return 'ERR'}})()")

# 先播 idle8 让分屏出现
pg.ev("window.__l2play && window.__l2play('idle8')")
time.sleep(2.5)
print('idle8 后 Param373 =', pg.ev(VAL % 'Param373'))

# ② 逐值设 Param373，看画面变化率
CANVAS_DIFF = """
(function(){
  try{
    var cv = document.querySelector('#l2wrap canvas') || document.querySelector('canvas');
    if(!cv) return 'NO_CANVAS';
    if(!window.__shotA){ window.__shotA = cv.toDataURL('image/png'); return 'BASELINE'; }
    var a = window.__shotA, b = cv.toDataURL('image/png');
    if(a === b){ return 'SAME'; }
    return 'DIFF len:' + a.length + '->' + b.length;
  }catch(e){ return 'ERR ' + e; }
})()
"""

print('\n=== 逐值设 Param373（看画面是否变）===')
for v in [0, 5, 9.42, 15, 20]:
    r = pg.ev(SETP % ('Param373', v))
    time.sleep(0.6)
    d = pg.ev(CANVAS_DIFF)
    print('  设 %-6s 读回 %-8s 画面: %s' % (v, r, str(d)[:60]))

# ③ 真实拖 TouchDrag20（MoveCamera）
print('\n=== 真实拖 TouchDrag20（MoveCamera）===')
# 先找 TouchDrag20 屏幕位置
FIND = """
(function(){
  try{
    var m = window.__l2ModelRef(); var c = m.internalModel.coreModel;
    var n = c.getDrawableCount(); var idx = -1;
    for(var i=0;i<n;i++){ var id=c.getDrawableId(i); var s=id&&id.getString?id.getString():String(id);
      if(s==='TouchDrag20'){ idx=i; break; } }
    if(idx<0) return JSON.stringify({err:'no drawable'});
    var vp = c.getDrawableVertexPositions(idx);
    var ppu = m.internalModel.pixelsPerUnit || 1;
    var mx=0,my=0,vn=0;
    for(var i=0;i<vp.length;i+=2){ mx+=vp[i]; my+=vp[i+1]; vn++; }
    mx/=vn; my/=vn;
    var wp = m.worldTransform.apply(new PIXI.Point(mx*ppu, my*ppu));
    var r = (document.querySelector('#l2wrap canvas')||document.querySelector('canvas')).getBoundingClientRect();
    var sw = (m.parent && m.parent.width) || r.width;
    var sh = (m.parent && m.parent.height) || r.height;
    return JSON.stringify({x: Math.round(wp.x*r.width/sw), y: Math.round(wp.y*r.height/sh),
                           idx: idx, camBefore: null});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""
info = json.loads(pg.ev(FIND))
print('TouchDrag20 屏幕位置:', info)

if info.get('x') is not None:
    before = pg.ev(VAL % 'MoveCamera')
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': info['x'], 'y': info['y'],
                                        'button': 'left', 'clickCount': 1})
    for dx in range(1, 9):
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved',
                                            'x': info['x'] + dx * 15, 'y': info['y'],
                                            'button': 'left'})
        time.sleep(0.1)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased',
                                        'x': info['x'] + 120, 'y': info['y'],
                                        'button': 'left', 'clickCount': 1})
    time.sleep(1.0)
    after = pg.ev(VAL % 'MoveCamera')
    print('MoveCamera: %s -> %s  变化=%s' % (before, after, before != after))
else:
    print('拿不到 TouchDrag20 坐标')

# ④ 分屏线位置有没有 drag 命中
print('\n=== splitHitAt 能否命中 ===')
HIT = """
(function(){
  try{
    if(typeof splitHitAt !== 'function') return 'NO_FN';
    var out = [];
    for(var x=0; x<1370; x+=40){
      for(var y=200; y<800; y+=150){
        try{ var h = splitHitAt(x, y); if(h) out.push([x,y]); }catch(e){}
      }
    }
    return JSON.stringify({hits: out.slice(0,5), n: out.length});
  }catch(e){ return 'ERR '+e; }
})()
"""
print(pg.ev(HIT))
