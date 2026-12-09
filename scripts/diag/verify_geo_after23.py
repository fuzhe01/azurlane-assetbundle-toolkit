"""验证：点 TouchDrag23 后，TouchDrag24/25 的 drawable 是否变得不可见。

## 观察
顺序 23→24→25：点 23 后，24/25 的判定区坐标「消失」（FIND 扫不到）
顺序 25→24→23：点 25 后，24/23 也消失

## 假设
`touch_drag2X=1` 是**互斥的状态开关**（同一时刻只有一个生效），
真源里它们可能是「同一组参数的多个档位」，或者
moc3 的 keyform 在 `touch_drag23=1` 时把 24/25 的判定区 drawable 移到画布外。

## 本脚本
点 23 前后，逐个读 6 个区的 vis / bbox。
"""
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

GEO = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={};
  ['TouchDrag16','TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag36','TouchDrag37'].forEach(function(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ o[nm]='NO_DRAW'; return; }
    var r={};
    try{ r.vis=!!cm.getDrawableDynamicFlagIsVisible(di); }catch(e){}
    try{ r.op=+cm.getDrawableOpacity(di).toFixed(2); }catch(e){}
    try{
      var vs=cm.getDrawableVertexPositions(di);
      if(vs&&vs.length>=8){
        var xs=[],ys=[];
        for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
        r.bbox=[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
                +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
      }
    }catch(e){}
    o[nm]=r;
  });
  o._params={};
  ['touch_drag16','touch_drag23','touch_drag24','touch_drag25','touch_drag36','touch_drag37']
  .forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o._params[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null; }catch(e){}
  });
  return JSON.stringify(o);})()"""

FIND = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  var want='TouchDrag23';
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf(want)>=0) return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return '[]';})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='geo23')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(12)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('=== 点 23 前 ===')
    print(pg.ev(GEO))
    pt = pg.ev(FIND)
    print('23 坐标:', pt)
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
        time.sleep(1.5)
        print('\n=== 点 23 后 ===')
        print(pg.ev(GEO))
        print('组:', pg.ev("(function(){var m=window.__l2ModelRef();return m?m.internalModel.motionManager.state.currentGroup:null})()"))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass