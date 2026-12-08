"""诊断：为什么 60x60 网格扫描 touch_drag6/7/8 命中 0。

## 已知
- probe_dragzone_geo: TouchDrag6/7/8 vis=True op=1，Cubism 坐标中心 (25.5, 984.8)
- 60x60 网格扫描命中 0
- 页面有 __L2_HIT / __L2_LOCALHIT / __L2_HITALL 等出口

## 要查清
① 这些出口的签名（参数、返回结构）
② 判定区在画布内的实际位置（用 getDrawableVertexPositions 算）
③ 命中是否被 vis/op 过滤掉了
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

DIAG = r"""(function(){
  var o={};
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  o.imSize=[im.width,im.height];
  o.ppu=im.pixelsPerUnit;
  // ① 各出口的签名
  o.fns={};
  ['__L2_HIT','__L2_LOCALHIT','__L2_HITALL','__L2_LOCALHITALL','__L2_HITINFO','__L2_HITGEOM']
    .forEach(function(n){
      var f=window[n];
      o.fns[n]= typeof f==='function' ? (f.length+' args') : (typeof f);
    });
  // ② __L2_HITGEOM 看它给什么
  try{ o.geom=window.__L2_HITGEOM&&window.__L2_HITGEOM('TouchDrag6'); }catch(e){ o.geomErr=String(e).slice(0,80); }
  // ③ 判定区顶点（Cubism 原生坐标）
  o.zones={};
  ['TouchDrag6','TouchDrag7','TouchDrag8','TouchDrag23','TouchDrag24'].forEach(function(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ o.zones[nm]='NO_DRAW'; return; }
    var vs=cm.getDrawableVertexPositions(di);
    var vc=cm.getDrawableVertexCount(di);
    if(!vs||vs.length<8){ o.zones[nm]='NO_VERT'; return; }
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    o.zones[nm]={
      vis:(function(){try{return cm.getDrawableDynamicFlagIsVisible(di);}catch(e){return null}})(),
      op:(function(){try{return +cm.getDrawableOpacity(di).toFixed(2);}catch(e){return null}})(),
      vertN:vc,
      bbox:[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
            +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)],
      /* Cubism → 像素：x*ppu, -y*ppu（y 轴翻转），再相对画布中心 */
      pxBox:[+(Math.min.apply(null,xs)*o.ppu).toFixed(0),
             +(-Math.max.apply(null,ys)*o.ppu).toFixed(0),
             +(Math.max.apply(null,xs)*o.ppu).toFixed(0),
             +(-Math.min.apply(null,ys)*o.ppu).toFixed(0)]
    };
  });
  // ④ 画布/容器尺寸
  try{
    var cv=document.querySelector('#l2wrap canvas');
    if(cv){ var r=cv.getBoundingClientRect();
      o.canvas={rect:[+r.left.toFixed(0),+r.top.toFixed(0),+r.width.toFixed(0),+r.height.toFixed(0)],
                wh:[cv.width,cv.height]}; }
  }catch(e){ o.canvasErr=String(e).slice(0,60); }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='zdiag')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(DIAG)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1)[:3000])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass