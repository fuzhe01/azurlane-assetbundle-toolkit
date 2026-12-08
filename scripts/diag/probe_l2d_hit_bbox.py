"""Live2D 角色内容范围：用 __L2_LOCALHITALL 全网格扫描命中点并集。

## 为什么不用顶点
顶点坐标的换算容易错（ppu/画布/scale 三层嵌套）。而**命中网格**是页面自己算的，
它覆盖的就是「用户能点到的角色本体」——正是我们想统一的那个范围。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

SHIP = 'ougen_8'

CUT_TAB = r"""(function(k){
  var tl=document.getElementById('mTabs'); if(!tl) return 'NO';
  for(var i=0;i<tl.children.length;i++){
    var c=tl.children[i];
    if(c.dataset && c.dataset.k===k && !c.classList.contains('dis')){
      if(c.classList.contains('on')) return 'ALREADY';
      c.click(); return 'CLICKED';
    }
  }
  return 'NO_TAB:'+k;})(__K__)"""

SCAN = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  if(!wrap) return JSON.stringify({err:'NO_WRAP'});
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  if(typeof f!=='function') return JSON.stringify({err:'NO_FN'});
  var NX=160, NY=120;
  var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9,n=0;
  var names={};
  for(var iy=0;iy<=NY;iy++){
    for(var ix=0;ix<=NX;ix++){
      var cx=r.left+r.width*ix/NX, cy=r.top+r.height*iy/NY;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      n++;
      for(var k=0;k<h.length;k++){ names[h[k]]=(names[h[k]]||0)+1; }
      if(cx<x0)x0=cx; if(cx>x1)x1=cx;
      if(cy<y0)y0=cy; if(cy>y1)y1=cy;
    }
  }
  if(!n) return JSON.stringify({err:'NO_HIT', rect:[r.left,r.top,r.width,r.height]});
  return JSON.stringify({
    kind:'live2d-hitgrid',
    stage:[+r.left.toFixed(1),+r.top.toFixed(1),+r.width.toFixed(1),+r.height.toFixed(1)],
    hits:n, zones:Object.keys(names).length,
    contentStage:[+x0.toFixed(1),+y0.toFixed(1),+x1.toFixed(1),+y1.toFixed(1)],
    pct:[+((x0-r.left)/r.width*100).toFixed(2),
         +((y0-r.top)/r.height*100).toFixed(2),
         +((x1-x0)/r.width*100).toFixed(2),
         +((y1-y0)/r.height*100).toFixed(2)],
    centerPct:[+(((x0+x1)/2-r.left)/r.width*100).toFixed(2),
               +(((y0+y1)/2-r.top)/r.height*100).toFixed(2)],
    hPct:+((y1-y0)/r.height*100).toFixed(2),
    topZones:Object.keys(names).sort(function(a,b){return names[b]-names[a];}).slice(0,8)
  });})()"""


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {'raw': v[:200]}
    return v


pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={SHIP}',
                          win=(1400, 900), tag='l2dgrid')
try:
    time.sleep(12)
    print('切 Live2D:', pg.ev(CUT_TAB.replace('__K__', '"live2d"')))
    time.sleep(14)
    r = j(pg.ev(SCAN))
    print(json.dumps(r, ensure_ascii=False, indent=1))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass