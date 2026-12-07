"""从 moc3 顶点读 TouchDrag23/24 的实际屏幕位置，判定左/右。

真源配置里 23/24 完全对称（同 range、同 circle target:1），方向只体现在
**drawable 顶点坐标**上 —— 这是用户说的「判定区的互动效果」。
"""
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

GEO = r"""(function(){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var core=m.internalModel.coreModel;
    var out={};
    ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag26','TouchDrag27',
     'TouchDrag21','TouchDrag19'].forEach(function(n){
      var i=core.getDrawableIndex(n);
      if(i<0){ out[n]='NO_DRAWABLE'; return; }
      var vc=core.getDrawableVertexCount(i);
      var v=core.getDrawableVertices(i);
      var xs=[],ys=[];
      for(var k=0;k<vc;k++){ xs.push(v[k*2]); ys.push(v[k*2+1]); }
      if(!xs.length){ out[n]='NO_VERTS'; return; }
      out[n]={x0:+Math.min.apply(null,xs).toFixed(1),
              x1:+Math.max.apply(null,xs).toFixed(1),
              y0:+Math.min.apply(null,ys).toFixed(1),
              y1:+Math.max.apply(null,ys).toFixed(1),
              cx:+((Math.min.apply(null,xs)+Math.max.apply(null,xs))/2).toFixed(1),
              n:vc};
    });
    out.__canvas={w:+core.getCanvasWidth().toFixed(2), h:+core.getCanvasHeight().toFixed(2)};
    return JSON.stringify(out,null,1);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='hitgeo')
try:
    for _ in range(80):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(3)
    d = json.loads(pg.ev(GEO))
    cv = d.get('__canvas') or {}
    cw = cv.get('w') or 0
    print(f'画布: {cw} x {cv.get("h")}')
    print()
    print(f'{"drawable":14s} {"x范围":20s} {"y范围":20s} {"中心x":>8s}  位置')
    for k, v in d.items():
        if k.startswith('__') or not isinstance(v, dict):
            continue
        cx = v.get('cx') or 0
        if cw and (cx < 0 or cx > cw):
            pos = '画布外'
        elif cw and cx < cw / 2:
            pos = '左半'
        elif cw:
            pos = '右半'
        else:
            pos = '?'
        print(f"{k:14s} [{v['x0']:>7},{v['x1']:>7}] [{v['y0']:>7},{v['y1']:>7}] "
              f"{cx:>8}  {pos}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass