"""统一测量：静态立绘 / 无背景版 / Spine(CG) / Live2D 的缩放与画面位置。

## 用户要求（2026-12-08）
> 「我们应该先确定好静态立绘（包括无背景版）、spine 和 live2d 的缩放和相对画面位置再继续其它任务」

## 测量口径（同一把尺子）
对每个视图读：
  ① natural 尺寸（源图/模型画布）
  ② 显示尺寸（渲染后占的像素）
  ③ **有效缩放 k = 显示宽 / natural 宽**（关键：跨视图必须可比）
  ④ 显示区域相对 stage 的位置与居中偏移
  ⑤ 内容包围盒（真正有内容的那块）→ 相对 stage 的位置

## 判据
三个视图若「同一个人物在同一屏幕位置、同一大小」⇒ 缩放与位置已统一。
本脚本只测量，不改任何东西。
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

# 静态立绘 / 无背景版 的几何
IMG_GEO = r"""(function(){
  var stage=document.getElementById('imgStage');
  if(!stage) return JSON.stringify({err:'NO_STAGE'});
  var sr=stage.getBoundingClientRect();
  var m=stage.querySelector('img:not(#facePatch)');
  if(!m) return JSON.stringify({err:'NO_MAIN'});
  var mr=m.getBoundingClientRect();
  return JSON.stringify({
    kind:'img',
    src:(m.getAttribute('src')||'').split('/').slice(-1)[0],
    natural:[m.naturalWidth,m.naturalHeight],
    stage:[+sr.left.toFixed(1),+sr.top.toFixed(1),+sr.width.toFixed(1),+sr.height.toFixed(1)],
    disp:[+mr.left.toFixed(1),+mr.top.toFixed(1),+mr.width.toFixed(1),+mr.height.toFixed(1)],
    k:+(mr.width/m.naturalWidth).toFixed(5),
    kH:+(mr.height/m.naturalHeight).toFixed(5),
    relCenter:[+(((mr.left+mr.width/2)-sr.left)/sr.width*100).toFixed(2),
               +(((mr.top+mr.height/2)-sr.top)/sr.height*100).toFixed(2)],
    tf:m.style.transform||'none'
  });})()"""

# Live2D 的几何
L2D_GEO = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  var cr=cv.getBoundingClientRect();
  /* 模型画布尺寸（Cubism 单位 x ppu = 像素） */
  var ppu=im.pixelsPerUnit||1;
  var mw=im.width, mh=im.height;
  /* 显示变换：PIXI 的 scale + position */
  var sc=m.scale?m.scale.x:1;
  var pos=m.position?[+m.position.x.toFixed(1),+m.position.y.toFixed(1)]:null;
  return JSON.stringify({
    kind:'live2d',
    canvasPx:[mw,mh],
    canvasCubism:[+(mw/ppu).toFixed(2),+(mh/ppu).toFixed(2)],
    ppu:ppu,
    canvasRect:[+cr.left.toFixed(1),+cr.top.toFixed(1),+cr.width.toFixed(1),+cr.height.toFixed(1)],
    modelScale:+sc.toFixed(5),
    modelPos:pos,
    /* 有效缩放：模型画布像素 -> 屏幕像素 */
    k:+(sc*cr.width/mw).toFixed(5),
    relCenter:[+((cr.left+cr.width/2)-cr.left)/cr.width*100, 50],
    stageRel:[+cr.left.toFixed(1),+cr.top.toFixed(1),+cr.width.toFixed(1),+cr.height.toFixed(1)]
  });})()"""

# Spine 的几何（CG_v2 是渲染成图片显示的，走 img 路径；Spine 实时视图另算）
SPINE_GEO = r"""(function(){
  /* Spine 视图：可能是 canvas 或 img */
  var v=document.getElementById('mView');
  if(!v) return JSON.stringify({err:'NO_VIEW'});
  var cv=v.querySelector('canvas');
  if(cv){
    var cr=cv.getBoundingClientRect();
    return JSON.stringify({kind:'spine-canvas',
      canvasRect:[+cr.left.toFixed(1),+cr.top.toFixed(1),+cr.width.toFixed(1),+cr.height.toFixed(1)],
      canvasWH:[cv.width,cv.height]});
  }
  var m=v.querySelector('img');
  if(m){
    var mr=m.getBoundingClientRect();
    return JSON.stringify({kind:'spine-img',
      src:(m.getAttribute('src')||'').split('/').slice(-1)[0],
      natural:[m.naturalWidth,m.naturalHeight],
      disp:[+mr.left.toFixed(1),+mr.top.toFixed(1),+mr.width.toFixed(1),+mr.height.toFixed(1)],
      k:+(mr.width/m.naturalWidth).toFixed(5)});
  }
  return JSON.stringify({err:'NO_CANVAS_NO_IMG', html:v.innerHTML.slice(0,120)});
})()"""


def j(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {'raw': v}
    return v


pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={SHIP}',
                          win=(1400, 900), tag='unigeo')
try:
    time.sleep(12)
    print('=== 静态立绘（原图）===')
    print(' 切 tab:', pg.ev(CUT_TAB.replace('__K__', '"painting"')))
    time.sleep(4)
    a = j(pg.ev(IMG_GEO))
    print(' ', json.dumps(a, ensure_ascii=False))

    print('\n=== 无背景版 ===')
    print(' 切无背景:', pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"n\"]');if(b){b.click();return 'OK'}return 'NO_BTN'})()"))
    time.sleep(3)
    b = j(pg.ev(IMG_GEO))
    print(' ', json.dumps(b, ensure_ascii=False))
    # 切回原图
    pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"raw\"]');if(b)b.click();return 1})()")
    time.sleep(2)

    print('\n=== Spine ===')
    print(' 切 tab:', pg.ev(CUT_TAB.replace('__K__', '"spine"')))
    time.sleep(8)
    c = j(pg.ev(SPINE_GEO))
    print(' ', json.dumps(c, ensure_ascii=False))

    print('\n=== Live2D ===')
    print(' 切 tab:', pg.ev(CUT_TAB.replace('__K__', '"live2d"')))
    time.sleep(12)
    d = j(pg.ev(L2D_GEO))
    print(' ', json.dumps(d, ensure_ascii=False))

    print('\n=== 汇总（关键：k = 显示像素/源像素）===')
    for nm, rec in (('静态立绘', a), ('无背景版', b), ('Spine', c), ('Live2D', d)):
        k = rec.get('k')
        print(f'  {nm:8s} k={k}  自然/画布={rec.get("natural") or rec.get("canvasPx")}  '
              f'显示={rec.get("disp") or rec.get("canvasRect")}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass