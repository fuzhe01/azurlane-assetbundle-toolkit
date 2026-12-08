"""页面实测：无背景版的表情贴片是否真的贴在脸上。

## 方法
① 打开 ougen_8，切静态立绘，点表情1
② 截图（无背景版）
③ 用页面坐标算出贴片区域，与主图该区域做像素对比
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
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# 一次性：切无背景 → 点表情 → 读所有几何
RUN = r"""(function(){
  var o={};
  var main=document.querySelector('#imgStage img:not(#facePatch)');
  var pt=document.getElementById('facePatch');
  if(!main) return JSON.stringify({err:'NO_MAIN'});
  o.src=(main.getAttribute('src')||'').split('/').slice(-1)[0];
  o.nat=[main.naturalWidth,main.naturalHeight];
  var mr=main.getBoundingClientRect();
  o.mainRect=[+mr.left.toFixed(1),+mr.top.toFixed(1),+mr.width.toFixed(1),+mr.height.toFixed(1)];
  o.mainOffset=[main.offsetLeft,main.offsetTop,main.offsetWidth,main.offsetHeight];
  o.mainTf=main.style.transform;
  if(pt && pt.style.display!=='none'){
    var pr=pt.getBoundingClientRect();
    o.patchRect=[+pr.left.toFixed(1),+pr.top.toFixed(1),+pr.width.toFixed(1),+pr.height.toFixed(1)];
    o.patchSrc=(pt.getAttribute('src')||'').split('/').slice(-1)[0];
    o.patchStyle={left:pt.style.left,top:pt.style.top,width:pt.style.width,height:pt.style.height};
    /* 相对主图的百分比 */
    o.rel=[+((pr.left-mr.left)/mr.width*100).toFixed(3),
           +((pr.top-mr.top)/mr.height*100).toFixed(3),
           +(pr.width/mr.width*100).toFixed(3),
           +(pr.height/mr.height*100).toFixed(3)];
    /* 贴片的 CSS 效果 */
    var cs=getComputedStyle(pt);
    o.patchCss={mask:cs.maskImage||cs.webkitMaskImage||'none',
                opacity:cs.opacity, transform:cs.transform, zIndex:cs.zIndex};
  }else{ o.patch='HIDDEN'; }
  o.offsetApplied=window.__l2FaceOffsetApplied||null;
  o.space=window.__l2FaceSlotSpace||null;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='nface')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(5)
    # 点表情1
    print('点表情1:', pg.ev("(function(){var b=document.querySelector('#faceBar button[data-f=\"1\"]');if(b){b.click();return 'OK'}return 'NO_BTN'})()"))
    time.sleep(1.5)
    a = pg.ev(RUN)
    print('\n[原图]', a)
    # 切无背景
    print('\n切无背景:', pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"n\"]');if(b){b.click();return 'OK'}return 'NO_BTN'})()"))
    time.sleep(3)
    b = pg.ev(RUN)
    print('[无背景]', b)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass