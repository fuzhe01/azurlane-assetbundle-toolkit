"""页面实测：主图与贴片的**实际渲染尺寸**，找拉伸的源头。

## 用户给的证据
第一张图 = 一条**竖向模糊条带**，里面有白底、蓝色头发、橙色局部
第二张图 = 完整立绘

## 关键怀疑
那条竖条**看起来像主图被压窄**（而不是贴片被拉长）。
若主图的 CSS 宽高与 `out` 不成比例（`width` 和 `height` 被分别设了不同的比例），
主图就会被拉伸变形 —— 而贴片按 `slot_pct × 主图渲染尺寸` 定位，
主图一变，贴片位置全错。

## 判据（页面实测，不猜）
读：
1. 主图 `getBoundingClientRect()` 的 w/h（渲染尺寸）
2. 主图 `naturalWidth/naturalHeight`（原图尺寸）
3. 主图 `style.width / style.height`（CSS 设定值）
4. 贴片的 `getBoundingClientRect()`
5. stage 的 `getBoundingClientRect()`
⇒ 若 渲染宽高比 ≠ 原图宽高比 ⇒ 主图被拉伸，这就是真凶
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

PROBE = r"""(function(){
  var stage=document.getElementById('imgStage');
  if(!stage) return JSON.stringify({err:'NO_STAGE'});
  var main=stage.querySelector('img:not(#facePatch)');
  if(!main) return JSON.stringify({err:'NO_MAIN'});
  var pt=document.getElementById('facePatch');
  var mr=main.getBoundingClientRect();
  var sr=stage.getBoundingClientRect();
  var pr=pt?pt.getBoundingClientRect():null;
  return JSON.stringify({
    main_natural:[main.naturalWidth,main.naturalHeight],
    main_rect:[Math.round(mr.width*100)/100,Math.round(mr.height*100)/100],
    main_style_wh:[main.style.width,main.style.height],
    main_offsetWH:[main.offsetWidth,main.offsetHeight],
    main_ar: Math.round((mr.width/Math.max(1,mr.height))*10000)/10000,
    natural_ar: Math.round((main.naturalWidth/Math.max(1,main.naturalHeight))*10000)/10000,
    stage_rect:[Math.round(sr.width*100)/100,Math.round(sr.height*100)/100],
    stage_style:[stage.style.width,stage.style.height],
    patch_rect: pr?[Math.round(pr.width*100)/100,Math.round(pr.height*100)/100]:null,
    patch_style: pt?[pt.style.width,pt.style.height]:null,
    patch_natural: pt?[pt.naturalWidth,pt.naturalHeight]:null,
    tf: main.style.transform
  });})()"""

for ship in ('ougen_8', 'feiteliekaer_3', 'yixian_2'):
    pg = cdp_helper.open_page(
        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={ship}',
        win=(1400, 900), tag='ar_' + ship)
    try:
        time.sleep(9)
        for _ in range(30):
            r = pg.ev(CUT)
            if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
                break
            time.sleep(0.5)
        time.sleep(3.5)
        d = pg.ev(PROBE)
        if isinstance(d, str):
            d = json.loads(d)
        print(f'\n=== {ship} ===')
        for k, v in d.items():
            print(f'  {k}: {v}')
        if 'main_ar' in d and 'natural_ar' in d:
            diff = abs(d['main_ar'] - d['natural_ar']) / max(d['natural_ar'], 1e-9)
            print(f'  ⇒ 渲染AR vs 原图AR 差 {diff * 100:.2f}%  '
                  f'{"❌ 主图被拉伸" if diff > 0.01 else "✅ 主图未变形"}')
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass