"""诊断：两个顶点 API 返回的坐标系是否不同（这就是判定区尺寸差的根因？）。

## 差异
SIREN  hitTest.js L38:  `internal.getDrawableVertices(index)`   ← pixi-live2d-display 封装
我们  geomOf     L8260: `core.getDrawableVertexPositions(idx)`  ← Cubism Core 原生

## 要证
同一 drawable 上这两个 API 的返回值：
  · 量级是否差 ppu（278.5）倍
  · 若差 ppu 倍 ⇒ 我们把「像素域」当成「模型域」用 ⇒ P2V 又除一次 ppu ⇒ 判定区被缩小 278.5 倍
    ⇒ 实测 2.1 x 4.1 像素的荒谬尺寸
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

PROBE = r"""
(function(){
  try{
    var m=window.__l2ModelRef(); if(!m) return 'null';
    var im=m.internalModel, cm=im.coreModel;
    var out={ppu: im.pixelsPerUnit, w:im.width, h:im.height,
             origW:im.originalWidth, origH:im.originalHeight};
    var rows=[];
    ['TouchDrag23','TouchDrag24','TouchHead','TouchDrag28'].forEach(function(nm){
      var idx=cm.getDrawableIndex(nm);
      if(idx<0){ rows.push({n:nm, err:'no idx'}); return; }
      var a=cm.getDrawableVertexPositions(idx);
      var b=null;
      try{ b=im.getDrawableVertices?im.getDrawableVertices(idx):null; }catch(e){ b='ERR'; }
      function bb(p){
        if(!p||!p.length) return null;
        var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(var k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
        }
        return [+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)];
      }
      rows.push({n:nm, core:bb(a), internal:bb(b),
                 coreLen:a?a.length:0, intLen:(b&&b.length)?b.length:0});
    });
    out.rows=rows;
    return JSON.stringify(out, null, 1);
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""

tab = Tab('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d')
try:
    for _ in range(90):
        if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "return m?1:0})()") == 1:
            break
        time.sleep(0.5)
    time.sleep(3)
    tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
    time.sleep(3)
    print(tab.ev(PROBE))
finally:
    tab.close()
