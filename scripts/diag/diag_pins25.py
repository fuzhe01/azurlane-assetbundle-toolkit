"""查 actionStatePins 里是否有 touch_drag25（P_STATE=30 的污染源）。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

FIND = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0)
      return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return '{}';})()"""

PINS = r"""(function(){
  var p=(window.__actionStatePinsByModel||{})['feiteliekaer_4']||{};
  var o={all:Object.keys(p).length,
         has25:Object.prototype.hasOwnProperty.call(p,'touch_drag25'),
         v25:p['touch_drag25'],
         drag:[], param:[], gf:[]};
  Object.keys(p).forEach(function(k){
    if(/touch_drag/.test(k)) o.drag.push([k,p[k]]);
    else if(/^Param/.test(k)) o.param.push([k,p[k]]);
    else o.gf.push([k,p[k]]);
  });
  o.drag=o.drag.slice(0,20);
  o.gf=o.gf.slice(0,10);
  o.paramCount=o.param.length;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pins25')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('=== idle1 下 pins ===')
    print(pg.ev(PINS))
    pt = pg.ev(FIND)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = []
    if isinstance(pt, list) and len(pt) == 2:
        sx, sy = pt
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.2)
        print('\n=== 点击后 pins ===')
        print(pg.ev(PINS))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass