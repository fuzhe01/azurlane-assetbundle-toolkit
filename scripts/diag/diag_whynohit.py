"""查为什么 __L2_LOCALHITALL 在 bbox 存在时仍返回空。

## 矛盾
- drawable 几何正常：TouchDrag24 bbox=[1.1,-2.9,3.2,0.3]、vis=true、op=1
- 但 __L2_LOCALHITALL 在点击其中心时返回 []

## 可能
① localHitAll 有「可见性/面积/inView」过滤
② 屏幕→V 空间换算在不同状态下变化
③ 点 25 之后某个参数让 24/23 的某个 drawable 被排除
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
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var wrap=document.getElementById('l2wrap');
  var wr=wrap.getBoundingClientRect();
  var o={};
  /* ① 用 drawable bbox 中心算屏幕坐标，再问 localHit */
  function probe(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){ return null; }
    if(di<0) return {err:'NO_DRAW'};
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8) return {err:'NO_VERT'};
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    var cx=(Math.min.apply(null,xs)+Math.max.apply(null,xs))/2;
    var cy=(Math.min.apply(null,ys)+Math.max.apply(null,ys))/2;
    /* Cubism 顶点 → 页面坐标（用页面自己的换算：drawable 顶点就是 hitAt 的输入）*/
    var loc=window.__L2_HIT?window.__L2_HIT(cx,cy):null;
    var locName=(typeof loc==='string')?loc:(loc&&(loc.name||loc.id));
    /* 同时问 LOCALHITALL 在这个 Cubism 点对应的屏幕点 */
    var W=cm.getDrawableCount?1651:1651;
    return {bbox_center:[+cx.toFixed(2),+cy.toFixed(2)],
            hitAtResult:locName||null};
  }
  ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag16'].forEach(function(n){
    o[n]=probe(n);
  });
  /* ② 直接扫 __L2_HIT（吃 V 空间）找 24/25 */
  var f=window.__L2_HIT;
  var found={};
  for(var iy=-30;iy<=30;iy++){
    for(var ix=-30;ix<=30;ix++){
      var vx=ix*0.5, vy=iy*0.5;
      var h=null; try{ h=f(vx,vy); }catch(e){ continue; }
      var nm=(typeof h==='string')?h:(h&&(h.name||h.id));
      if(!nm) continue;
      if(/TouchDrag2[345]|TouchDrag16/.test(nm)){
        if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
        var v=found[nm]; v.n++;
        if(vx<v.minx)v.minx=vx; if(vx>v.maxx)v.maxx=vx;
        if(vy<v.miny)v.miny=vy; if(vy>v.maxy)v.maxy=vy;
      }
    }
  }
  o.vspace_hits={};
  for(var k2 in found){
    var v2=found[k2];
    o.vspace_hits[k2]={n:v2.n, box:[+v2.minx.toFixed(1),+v2.miny.toFixed(1),
                                    +v2.maxx.toFixed(1),+v2.maxy.toFixed(1)]};
  }
  o.group=(m.internalModel.motionManager.state||{}).currentGroup;
  o.params={};
  ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o.params[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null; }catch(e){}
  });
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='whynohit')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(12)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('=== 初始（未点击）===')
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass