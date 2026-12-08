"""终局验证：页面实际渲染 vs 理论正确位置，逐像素比对。

## 已完成的三层验证（全部指向"位置正确"）
```
① 纯几何：align 换算位置 = 全图最优（ougen_8 差 -1,+0；2b 差 0,0）
② 接缝：③ align换算 = 18.225 == ① 原图 18.225
③ 尺度：贴片在两图的尺度比 = 1.0000（完全相同）
```
⇒ 理论上页面应该完美对齐。但用户说还不对。

## 本脚本：抓页面真实渲染，与"贴片应落位置"逐像素比
用 CDP 截图，切无背景版，点表情，然后：
  · 从页面读 patchRect 与 mainRect
  · 算出「贴片相对主图内容的归一化位置」
  · 与理论的（align 换算后）比对
并且**直接采样页面像素**，看贴片区域是否与主图内容连续。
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

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

GEO = r"""(function(){
  var stage=document.getElementById('imgStage');
  var main=stage?stage.querySelector('img:not(#facePatch)'):null;
  var pt=document.getElementById('facePatch');
  if(!stage||!main) return JSON.stringify({err:'NO_STAGE'});
  var sr=stage.getBoundingClientRect(), mr=main.getBoundingClientRect();
  var o={src:(main.getAttribute('src')||'').split('/').slice(-1)[0],
         nat:[main.naturalWidth,main.naturalHeight],
         stage:[+sr.left.toFixed(2),+sr.top.toFixed(2),+sr.width.toFixed(2),+sr.height.toFixed(2)],
         main:[+mr.left.toFixed(2),+mr.top.toFixed(2),+mr.width.toFixed(2),+mr.height.toFixed(2)],
         mainOff:[main.offsetLeft,main.offsetTop,main.offsetWidth,main.offsetHeight],
         tf:main.style.transform,
         space:(window.__l2FaceSlotSpace||null)};
  if(pt && pt.style.display!=='none'){
    var pr=pt.getBoundingClientRect();
    o.patch=[+pr.left.toFixed(2),+pr.top.toFixed(2),+pr.width.toFixed(2),+pr.height.toFixed(2)];
    o.patchCss={left:pt.style.left,top:pt.style.top,width:pt.style.width,height:pt.style.height,
                transform:pt.style.transform};
    /* 贴片相对主图显示区的归一化位置（这是页面真实摆放） */
    o.relPage=[+((pr.left-mr.left)/mr.width*100).toFixed(3),
               +((pr.top-mr.top)/mr.height*100).toFixed(3),
               +(pr.width/mr.width*100).toFixed(3),
               +(pr.height/mr.height*100).toFixed(3)];
  }
  o.offApplied=window.__l2FaceOffsetApplied||null;
  return JSON.stringify(o);})()"""

# 采样页面像素：在贴片边界内外各取一行，看是否连续
SAMPLE = r"""(function(){
  var pt=document.getElementById('facePatch');
  var main=document.querySelector('#imgStage img:not(#facePatch)');
  if(!pt||!main) return JSON.stringify({err:'NO_PT'});
  var pr=pt.getBoundingClientRect();
  /* 用 canvas 抓整块 stage 区域再比对（跨域同源可读） */
  var cv=document.createElement('canvas');
  var W=Math.round(pr.width), H=Math.round(pr.height);
  cv.width=W+20; cv.height=H+20;
  var cx=cv.getContext('2d');
  /* 把主图与贴片按页面坐标画进来，然后看接缝 */
  var mr=main.getBoundingClientRect();
  var ox=mr.left-(pr.left-10), oy=mr.top-(pr.top-10);
  try{ cx.drawImage(main, ox, oy, mr.width, mr.height); }catch(e){ return JSON.stringify({err:'DRAW_MAIN:'+e}); }
  var pre=null;
  try{ pre=cx.getImageData(0,0,cv.width,cv.height).data.slice(0); }catch(e){}
  try{ cx.drawImage(pt, 10, 10, W, H); }catch(e){ return JSON.stringify({err:'DRAW_PT:'+e}); }
  var post=null;
  try{ post=cx.getImageData(0,0,cv.width,cv.height).data; }catch(e){}
  if(!pre||!post) return JSON.stringify({err:'NO_PIXELS'});
  /* 沿贴片四条边（在内 1px / 外 1px）算 RGB 差 */
  function px(d,x,y){ var i=(y*cv.width+x)*4; return [d[i],d[i+1],d[i+2]]; }
  function diff(a,b){ return (Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1])+Math.abs(a[2]-b[2]))/3; }
  var sum=0,n=0;
  for(var x=10;x<10+W;x++){
    var yIn=11, yOut=9;                    /* 上边 */
    sum+=diff(px(post,x,yIn),px(post,x,yOut)); n++;
    var yIn2=10+H-2, yOut2=10+H;
    sum+=diff(px(post,x,yIn2),px(post,x,yOut2)); n++;
  }
  for(var y=10;y<10+H;y++){
    var xIn=11, xOut=9;
    sum+=diff(px(post,xIn,y),px(post,xOut,y)); n++;
    var xIn2=10+W-2, xOut2=10+W;
    sum+=diff(px(post,xIn2,y),px(post,xOut2,y)); n++;
  }
  return JSON.stringify({seamDiff:+(sum/Math.max(1,n)).toFixed(2), samples:n});})()"""

pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={SHIP}',
                          win=(1400, 900), tag='final')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(5)

    print('=== 原图 ===')
    print(' 点表情1:', pg.ev("(function(){var b=document.querySelector('#faceBar button[data-f=\"1\"]');if(b){b.click();return 'OK'}return 'NO_BTN'})()"))
    time.sleep(1.5)
    a = pg.ev(GEO)
    print(' ', a)
    print(' 接缝采样:', pg.ev(SAMPLE))

    print('\n=== 无背景版 ===')
    pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"n\"]');if(b)b.click();return 1})()")
    time.sleep(3)
    b = pg.ev(GEO)
    print(' ', b)
    print(' 接缝采样:', pg.ev(SAMPLE))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass