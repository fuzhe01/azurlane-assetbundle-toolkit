"""用页面自己的坐标系反推：hitAll 在什么 pv 坐标下能命中 TouchDrag6。

## 关键
`localHitAll(cx,cy)` = `hitAll(P2V(lp.x/ppu, lp.y/ppu))`
⇒ `hitAll` 吃的是 **P2V 空间**（画布中心原点、y 向上、单位=Cubism）
⇒ 顶点值（980.9）是**另一种坐标**，直接比会错

## 本脚本
在 P2V 空间网格扫描，找命中 TouchDrag6 的 pv 坐标，再换算成顶点值对照。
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

# 直接在 P2V 空间扫（用页面自己的 hitAll 出口）
SCAN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel, ppu=im.pixelsPerUnit||1;
  var cux=im.width/ppu, cuy=im.height/ppu;
  var f=window.__l2HitAll||window.__l2hitAll;
  if(typeof f!=='function'){
    /* 找所有可能的 hitAll 出口 */
    var ks=Object.keys(window).filter(function(k){return /hitall/i.test(k);});
    return JSON.stringify({err:'NO_HITALL', keys:ks});
  }
  var out={cux:+cux.toFixed(2), cuy:+cuy.toFixed(2), found:{}};
  var N=120;
  for(var iy=0;iy<=N;iy++){
    for(var ix=0;ix<=N;ix++){
      /* P2V 空间：x 从 -cux/2 到 +cux/2，y 从 -cuy/2 到 +cuy/2 */
      var pvx=-cux/2 + cux*ix/N;
      var pvy=-cuy/2 + cuy*iy/N;
      var h=null;
      try{ h=f(pvx,pvy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      for(var k=0;k<h.length;k++){
        var nm=h[k]&&h[k].name;
        if(!nm) continue;
        if(/TouchDrag[678]$/.test(nm)||/TouchIdle23$/.test(nm)){
          if(!out.found[nm]) out.found[nm]={n:0,sumx:0,sumy:0};
          out.found[nm].n++; out.found[nm].sumx+=pvx; out.found[nm].sumy+=pvy;
        }
      }
    }
  }
  var r={};
  Object.keys(out.found).forEach(function(k){
    var v=out.found[k];
    r[k]={n:v.n, pv:[+(v.sumx/v.n).toFixed(2), +(v.sumy/v.n).toFixed(2)]};
  });
  out.found=r;
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pvscan')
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
    print(json.dumps(r, ensure_ascii=False, indent=1)[:1500])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass