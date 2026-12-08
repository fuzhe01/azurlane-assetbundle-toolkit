"""用 __L2_HITALL（屏幕坐标）做细网格扫描，找 touch_drag6/7/8 的实际屏幕位置。

## 之前失败的原因
60x60 网格太粗（每格 ~17px），而判定区只有 ~13x8 Cubism 单位（≈ 几百像素中的一小块）。
本脚本用 200x200 细网格。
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

SCAN = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  if(!wrap) return JSON.stringify({err:'NO_WRAP'});
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_HITALL;
  if(typeof f!=='function') return JSON.stringify({err:'NO_FN'});
  var found={}, total=0;
  var NX=200, NY=140;
  for(var iy=0;iy<=NY;iy++){
    for(var ix=0;ix<=NX;ix++){
      var cx=r.left+r.width*ix/NX, cy=r.top+r.height*iy/NY;
      var h=null;
      try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      total++;
      for(var k=0;k<h.length;k++){
        var nm=h[k];
        if(!nm) continue;
        if(/TouchDrag[678]$/.test(nm)||/TouchIdle23$/.test(nm)||/TouchDrag2[34]$/.test(nm)){
          if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
          var v=found[nm]; v.n++;
          if(cx<v.minx)v.minx=cx; if(cx>v.maxx)v.maxx=cx;
          if(cy<v.miny)v.miny=cy; if(cy>v.maxy)v.maxy=cy;
        }
      }
    }
  }
  var out={rect:[+r.left.toFixed(0),+r.top.toFixed(0),+r.width.toFixed(0),+r.height.toFixed(0)],
           hitPoints:total, zones:{}};
  Object.keys(found).forEach(function(k){
    var v=found[k];
    out.zones[k]={n:v.n,
      cx:Math.round((v.minx+v.maxx)/2), cy:Math.round((v.miny+v.maxy)/2),
      box:[Math.round(v.minx),Math.round(v.miny),Math.round(v.maxx),Math.round(v.maxy)]};
  });
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='fine')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(SCAN)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass