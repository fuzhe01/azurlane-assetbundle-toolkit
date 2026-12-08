"""定位 touch_drag6/7/8 判定区的屏幕坐标，用于真实点击。

## 已知（probe_dragzone_geo.py）
```
internalModel: 9449x5570, ppu=278.5
TouchDrag6/7/8: vis=True op=1，中心 (25.5, 984.8)（Cubism 原生坐标，中心原点 y 向上）
```
## 换算
Cubism 原生坐标 → 屏幕：需要 internalModel 的变换矩阵 + canvas 位置。
页面有 `__L2_LOCALHIT` 出口可直接反查：给屏幕点返回命中的区名。
⇒ 反向遍历屏幕网格，找出哪些点命中 TouchDrag6/7/8。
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

# 先把模型坐标算成屏幕坐标（用页面自己的矩阵）
GEO = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  var canvas=m.parent&&m.parent.getBoundingClientRect?null:null;
  var cr=null;
  try{
    var el=m.app.view||(m.parent&&m.parent.view);
    if(el) cr=el.getBoundingClientRect();
  }catch(e){}
  if(!cr) return JSON.stringify({err:'NO_CANVAS'});
  /* PIXI 的 m.transform 是显示对象的全局变换，localToGlobal 可直接用 */
  var out={canvas:[cr.left,cr.top,cr.width,cr.height], zones:{}};
  ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(nm){
    var di=-1;
    try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ out.zones[nm]='NO_DRAW'; return; }
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8){ out.zones[nm]='NO_VERT'; return; }
    /* 取 4 个顶点的中心（Cubism 原生坐标） */
    var cx=0, cy=0, n=0;
    for(var k=0;k<vs.length;k+=2){ cx+=vs[k]; cy+=vs[k+1]; n++; }
    cx/=n; cy/=n;
    /* Cubism 坐标 → PIXI 本地坐标：x=Px=Px, y 需要翻转（ppu） */
    var ppu=im.pixelsPerUnit||1;
    var lx=cx*ppu, ly=-cy*ppu;
    var gp=null;
    try{ gp=m.toGlobal(new PIXI.Point(lx,ly)); }catch(e){}
    if(gp){
      out.zones[nm]={cubism:[+cx.toFixed(1),+cy.toFixed(1)],
                     screen:[+gp.x.toFixed(0),+gp.y.toFixed(0)],
                     vis:(function(){try{return cm.getDrawableDynamicFlagIsVisible(di);}catch(e){return null}})()};
    }else{ out.zones[nm]='TO_GLOBAL_FAIL'; }
  });
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='zonegeo')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(GEO)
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