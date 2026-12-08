"""页面实测：贴片是否真的贴合脸部。

## 用户报告
「脸贴图的位置未完全贴合原图，有的比较贴合，有的则根本没有覆盖原图的对应正确位置」

## 方法
对多个皮肤：打开页面 → 点表情 → 量贴片 rect + 主图 rect
→ 算贴片在主图中的相对位置，与 slot_pct 对比
→ 并截图看实际覆盖（用 shot_budget 判色差）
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

# 点第一个表情按钮
PICK = r"""(function(){
  var bar=document.getElementById('faceBar');
  if(!bar) return 'NO_BAR';
  var bs=bar.querySelectorAll('button[data-f]');
  if(!bs.length) return 'NO_BTN';
  for(var i=0;i<bs.length;i++){
    var n=+bs[i].dataset.f;
    if(n>0){ bs[i].click(); return 'CLICKED:'+n; }
  }
  return 'NO_POSITIVE';})()"""

MEASURE = r"""(function(){
  var stage=document.getElementById('imgStage');
  var main=stage?stage.querySelector('img:not(#facePatch)'):null;
  var pt=document.getElementById('facePatch');
  if(!stage||!main) return JSON.stringify({err:'NO_STAGE'});
  var sr=stage.getBoundingClientRect();
  var mr=main.getBoundingClientRect();
  var o={main:{l:+(mr.left-sr.left).toFixed(1), t:+(mr.top-sr.top).toFixed(1),
               w:+mr.width.toFixed(1), h:+mr.height.toFixed(1)},
         src:(main.getAttribute('src')||'').split('/').slice(-1)[0],
         nat:[main.naturalWidth,main.naturalHeight],
         ptDisplay: pt? getComputedStyle(pt).display : 'NO_PT'};
  if(pt && pt.style.display!=='none'){
    var pr=pt.getBoundingClientRect();
    var relL=(pr.left-mr.left)/mr.width*100;
    var relT=(pr.top-mr.top)/mr.height*100;
    var relW=pr.width/mr.width*100;
    var relH=pr.height/mr.height*100;
    o.patch={rel:[+relL.toFixed(2),+relT.toFixed(2),+relW.toFixed(2),+relH.toFixed(2)],
             src:(pt.getAttribute('src')||'').split('/').slice(-1)[0]};
  }
  return JSON.stringify(o);})()"""

SLOT = r"""(function(){
  var s=window.__l2FaceSlotOf?window.__l2FaceSlotOf():null;
  return JSON.stringify(s||{});})()"""

for ship in ('2b', 'a2', 'abeikelongbi_2', 'feiteliekaer_4'):
    pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={ship}',
                              win=(1400, 900), tag='fit_' + ship)
    try:
        time.sleep(11)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(4)
        pick = pg.ev(PICK)
        time.sleep(1.5)
        m = pg.ev(MEASURE)
        if isinstance(m, str):
            try:
                m = json.loads(m)
            except Exception:
                m = {'raw': m}
        print(f'\n=== {ship} ===')
        print(f'  点表情: {pick}')
        print(f'  主图: {m.get("src")} {m.get("nat")} rect={m.get("main")}')
        print(f'  贴片: {m.get("ptDisplay")} {m.get("patch")}')
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass