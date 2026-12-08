"""统一测量：角色**内容包围盒**在 stage 中的归一化位置与大小（跨视图可比）。

## 为什么要用内容包围盒而不是画布比
```
静态立绘 k=0.39043（相对源图像素）
Live2D   k=0.02791（相对模型画布 8000x4610，画布含大量空白）
⇒ 两个 k 不可比
```
真正可比的是：**角色本体的包围盒在 stage 中占多少、中心在哪**。

## 测量口径
对每个视图求「角色内容」在 stage 坐标系的 bbox：
- 静态立绘 / 无背景版 / Spine(CG)：图片的 **alpha bbox**（非透明区域）
- Live2D：所有 **可见且不透明** drawable 顶点的并集
输出：bbox 相对 stage 的 [x%, y%, w%, h%] + 中心 + 高占比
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

# 图片视图：用 canvas 读 alpha bbox（跨域同源，可读）
IMG_BBOX = r"""(function(){
  var stage=document.getElementById('imgStage');
  if(!stage) return JSON.stringify({err:'NO_STAGE'});
  var m=stage.querySelector('img:not(#facePatch)');
  if(!m) return JSON.stringify({err:'NO_MAIN'});
  if(!m.complete || !m.naturalWidth) return JSON.stringify({err:'NOT_LOADED'});
  var sr=stage.getBoundingClientRect(), mr=m.getBoundingClientRect();
  /* 把图绘制到离屏 canvas，读 alpha bbox（采样 1/8 提速） */
  var SW=Math.max(8,Math.floor(m.naturalWidth/8)), SH=Math.max(8,Math.floor(m.naturalHeight/8));
  var cv=document.createElement('canvas'); cv.width=SW; cv.height=SH;
  var cx=cv.getContext('2d');
  cx.drawImage(m,0,0,SW,SH);
  var d;
  try{ d=cx.getImageData(0,0,SW,SH).data; }catch(e){ return JSON.stringify({err:'TAINT:'+e}); }
  var x0=SW,y0=SH,x1=-1,y1=-1;
  for(var y=0;y<SH;y++){
    for(var x=0;x<SW;x++){
      if(d[(y*SW+x)*4+3] > 8){
        if(x<x0)x0=x; if(x>x1)x1=x;
        if(y<y0)y0=y; if(y>y1)y1=y;
      }
    }
  }
  if(x1<0) return JSON.stringify({err:'ALL_TRANSPARENT'});
  /* 源图比例 → 显示坐标 → stage 归一化 */
  var kx=mr.width/m.naturalWidth, ky=mr.height/m.naturalHeight;
  var bx0=mr.left+(x0/SW)*mr.width, bx1=mr.left+((x1+1)/SW)*mr.width;
  var by0=mr.top +(y0/SH)*mr.height, by1=mr.top +((y1+1)/SH)*mr.height;
  return JSON.stringify({
    kind:'img',
    src:(m.getAttribute('src')||'').split('/').slice(-1)[0],
    natural:[m.naturalWidth,m.naturalHeight],
    stage:[+sr.left.toFixed(1),+sr.top.toFixed(1),+sr.width.toFixed(1),+sr.height.toFixed(1)],
    contentStage:[+bx0.toFixed(1),+by0.toFixed(1),+bx1.toFixed(1),+by1.toFixed(1)],
    pct:[+((bx0-sr.left)/sr.width*100).toFixed(2),
         +((by0-sr.top)/sr.height*100).toFixed(2),
         +((bx1-bx0)/sr.width*100).toFixed(2),
         +((by1-by0)/sr.height*100).toFixed(2)],
    centerPct:[+(((bx0+bx1)/2-sr.left)/sr.width*100).toFixed(2),
               +(((by0+by1)/2-sr.top)/sr.height*100).toFixed(2)],
    hPct:+((by1-by0)/sr.height*100).toFixed(2)
  });})()"""

# Live2D：可见 drawable 顶点并集 → 屏幕 → stage
L2D_BBOX = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  var cvEl=document.querySelector('#l2wrap canvas');
  if(!cvEl) return JSON.stringify({err:'NO_CANVAS'});
  var cr=cvEl.getBoundingClientRect();
  var ppu=im.pixelsPerUnit||1;
  var sc=m.scale?m.scale.x:1;
  var pos=m.position?{x:m.position.x,y:m.position.y}:{x:0,y:0};
  var n=cm.getDrawableCount?cm.getDrawableCount():0;
  var minX=1e9,minY=1e9,maxX=-1e9,maxY=-1e9,cnt=0;
  for(var i=0;i<n;i++){
    var vis=false,op=0;
    try{ vis=!!cm.getDrawableDynamicFlagIsVisible(i); }catch(e){ continue; }
    if(!vis) continue;
    try{ op=cm.getDrawableOpacity(i); }catch(e){ op=1; }
    if(op<0.02) continue;
    var vs=cm.getDrawableVertexPositions(i);
    if(!vs||vs.length<8) continue;
    for(var k=0;k<vs.length;k+=2){
      var vx=vs[k], vy=vs[k+1];
      /* Cubism 顶点 → 模型本地像素（ppu 已含在顶点里，见 probe 实测）
         页面 P2V 用 (px-cux/2, cuy/2-py) ⇒ 这里反向：屏幕 = 画布中心 + (vx*sc, -vy*sc) */
      var sx = cr.left + cr.width/2 + vx*sc*(cr.width/im.width);
      var sy = cr.top  + cr.height/2 - vy*sc*(cr.height/im.height);
      if(sx<minX)minX=sx; if(sx>maxX)maxX=sx;
      if(sy<minY)minY=sy; if(sy>maxY)maxY=sy;
      cnt++;
    }
  }
  if(cnt===0) return JSON.stringify({err:'NO_VISIBLE_VERTEX', drawables:n});
  var stage=document.getElementById('l2wrap');
  var sr=stage?stage.getBoundingClientRect():cr;
  return JSON.stringify({
    kind:'live2d',
    canvasPx:[im.width,im.height],
    canvasRect:[+cr.left.toFixed(1),+cr.top.toFixed(1),+cr.width.toFixed(1),+cr.height.toFixed(1)],
    stage:[+sr.left.toFixed(1),+sr.top.toFixed(1),+sr.width.toFixed(1),+sr.height.toFixed(1)],
    verts:cnt,
    contentStage:[+minX.toFixed(1),+minY.toFixed(1),+maxX.toFixed(1),+maxY.toFixed(1)],
    pct:[+((minX-sr.left)/sr.width*100).toFixed(2),
         +((minY-sr.top)/sr.height*100).toFixed(2),
         +((maxX-minX)/sr.width*100).toFixed(2),
         +((maxY-minY)/sr.height*100).toFixed(2)],
    centerPct:[+(((minX+maxX)/2-sr.left)/sr.width*100).toFixed(2),
               +(((minY+maxY)/2-sr.top)/sr.height*100).toFixed(2)],
    hPct:+((maxY-minY)/sr.height*100).toFixed(2)
  });})()"""


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {'raw': v[:200]}
    return v


pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={SHIP}',
                          win=(1400, 900), tag='bbox')
try:
    time.sleep(12)
    res = {}

    pg.ev(CUT_TAB.replace('__K__', '"painting"'))
    time.sleep(4)
    res['静态立绘'] = j(pg.ev(IMG_BBOX))

    pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"n\"]');if(b)b.click();return 1})()")
    time.sleep(3)
    res['无背景版'] = j(pg.ev(IMG_BBOX))

    pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"raw\"]');if(b)b.click();return 1})()")
    time.sleep(2)

    pg.ev(CUT_TAB.replace('__K__', '"spine"'))
    time.sleep(8)
    res['Spine'] = j(pg.ev(IMG_BBOX))

    pg.ev(CUT_TAB.replace('__K__', '"live2d"'))
    time.sleep(12)
    res['Live2D'] = j(pg.ev(L2D_BBOX))

    print('=== 各视图：角色内容包围盒（相对 stage 百分比）===\n')
    print(f'{"视图":10s} {"内容 bbox [x,y,w,h] %":42s} {"中心%":18s} {"高度占比":>8s}')
    print('-' * 90)
    for nm in ('静态立绘', '无背景版', 'Spine', 'Live2D'):
        r = res[nm]
        if r.get('err'):
            print(f'  {nm:8s} ERR: {r["err"]}')
            continue
        p = r.get('pct')
        c = r.get('centerPct')
        print(f'  {nm:8s} {str(p):42s} {str(c):18s} {r.get("hPct"):>8}')

    print('\n=== 判据 ===')
    base = res.get('静态立绘', {})
    if base.get('pct'):
        bx, by, bw, bh = base['pct']
        for nm in ('无背景版', 'Spine', 'Live2D'):
            r = res.get(nm, {})
            p = r.get('pct')
            if not p:
                continue
            dx, dy = p[0] - bx, p[1] - by
            dw, dh = p[2] - bw, p[3] - bh
            print(f'  {nm:8s} 相对静态立绘: Δx={dx:+.2f}% Δy={dy:+.2f}% '
                  f'Δw={dw:+.2f}% Δh={dh:+.2f}%')
    print('\n（Δ 都接近 0 ⇒ 三视图已统一；否则需要调缩放/位置）')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass