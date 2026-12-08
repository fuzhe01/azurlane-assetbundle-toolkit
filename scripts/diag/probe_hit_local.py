"""用 __L2_HIT（画布本地坐标）细网格扫描，找判定区。

## 关键区别（本轮查明）
- `__L2_HIT(x,y)`     = `hitAt(x,y)`      ⇒ 吃**画布本地坐标**
- `__L2_LOCALHITALL`  = 吃**屏幕坐标**，内部 `mdl.toLocal` 转换
- `__L2_HITALL`       = 文档说是"含点候选集合"，但实测返回空

本脚本用 `__L2_HIT` + 画布本地坐标扫描。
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
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  var f=window.__L2_HIT;
  if(typeof f!=='function') return JSON.stringify({err:'NO_FN'});
  var W=cv.width, H=cv.height;
  var out={canvasWH:[W,H], hitPoints:0, zones:{}, samples:[]};
  var NX=160, NY=110;
  for(var iy=0;iy<=NY;iy++){
    for(var ix=0;ix<=NX;ix++){
      var lx=W*ix/NX, ly=H*iy/NY;
      var h=null;
      try{ h=f(lx,ly); }catch(e){ continue; }
      if(!h) continue;
      var nm=(typeof h==='string')?h:(h.name||h.id);
      if(!nm) continue;
      out.hitPoints++;
      if(out.samples.length<8) out.samples.push({at:[Math.round(lx),Math.round(ly)],name:nm});
      if(/TouchDrag[678]$/.test(nm)||/TouchIdle23$/.test(nm)){
        if(!out.zones[nm]) out.zones[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
        var v=out.zones[nm]; v.n++;
        if(lx<v.minx)v.minx=lx; if(lx>v.maxx)v.maxx=lx;
        if(ly<v.miny)v.miny=ly; if(ly>v.maxy)v.maxy=ly;
      }
    }
  }
  var z={};
  Object.keys(out.zones).forEach(function(k){
    var v=out.zones[k];
    z[k]={n:v.n, cx:Math.round((v.minx+v.maxx)/2), cy:Math.round((v.miny+v.maxy)/2),
          box:[Math.round(v.minx),Math.round(v.miny),Math.round(v.maxx),Math.round(v.maxy)]};
  });
  out.zones=z;
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='localhit')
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
    print(json.dumps(r, ensure_ascii=False, indent=1)[:2000])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass