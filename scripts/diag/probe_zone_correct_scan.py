"""按正确坐标映射（顶点=像素，相对画布左上角）扫判定区。

## 关键（本轮确认）
`getDrawableVertexPositions` 返回的是**像素坐标，相对画布左上角**，不是 Cubism 原生坐标。
证据：
```
画布 Cubism 尺寸 = im.width/ppu = 9449/278.5 = 33.93 x 20.00
TouchDrag6 bbox = [19.6, 980.9, 33, 988.8]
  若为 Cubism 单位：y=980 >> 画布高 20 ⇒ 不可能
  若为像素：x 0.2%~0.35%, y 17.6%~17.8% ⇒ 画布内左上角，合理
```

## 本脚本
用「像素坐标 / 画布像素尺寸 = 归一化比例」，再映射到屏幕坐标扫描。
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
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  var cr=cv.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL||window.__l2LocalHitAll;
  if(typeof f!=='function') return JSON.stringify({err:'NO_HIT'});
  var W=im.width, H=im.height;   // 画布像素尺寸
  var out={canvas:[+cr.left.toFixed(0),+cr.top.toFixed(0),+cr.width.toFixed(0),+cr.height.toFixed(0)],
           imWH:[W,H], found:{}};
  /* 对每个目标区：用顶点 bbox 中心（像素）→ 归一化 → 屏幕 */
  ['TouchDrag6','TouchDrag7','TouchDrag8','TouchDrag23','TouchDrag24','TouchIdle23'].forEach(function(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ out.found[nm]='NO_DRAW'; return; }
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8){ out.found[nm]='NO_VERT'; return; }
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    var cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2;
    var cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;
    /* 归一化 → 屏幕 */
    var sx=cr.left + cx/W*cr.width;
    var sy=cr.top  + cy/H*cr.height;
    /* 用页面命中出口验证这个点 */
    var hit=null;
    try{ hit=f(sx,sy); }catch(e){ hit='ERR:'+e; }
    var names=[];
    if(Array.isArray(hit)) hit.forEach(function(x){ names.push(typeof x==='string'?x:(x&&(x.name||x.id))); });
    else if(hit) names.push(typeof hit==='string'?hit:(hit.name||hit.id));
    out.found[nm]={px:[+cx.toFixed(0),+cy.toFixed(0)],
                   pct:[+(cx/W*100).toFixed(2),+(cy/H*100).toFixed(2)],
                   screen:[+sx.toFixed(0),+sy.toFixed(0)],
                   vis:(function(){try{return cm.getDrawableDynamicFlagIsVisible(di);}catch(e){return null}})(),
                   hit:names};
  });
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='correctscan')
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