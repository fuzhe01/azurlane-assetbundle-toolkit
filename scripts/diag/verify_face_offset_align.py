"""验证亚像素补偿 + 无背景版换算的**叠加顺序**是否正确。

## 顺序要求
① 先亚像素补偿（原图坐标系）：px += dx/naturalW*100
② 再 align 换算（原图→_n）
顺序反了会把 dx 也乘上 scale/tx，结果错。

## 判据
原图态：rel 应 = slot_pct + faceOffset/natural*100
无背景态：rel 应 = align(slot_pct + faceOffset)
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

PICK = r"""(function(){
  var bar=document.getElementById('faceBar'); if(!bar) return 'NO_BAR';
  var bs=bar.querySelectorAll('button[data-f]');
  for(var i=0;i<bs.length;i++){ if(+bs[i].dataset.f>0){ bs[i].click(); return 'P1'; } }
  return 'NO_BTN';})()"""

MEASURE = r"""(function(){
  var stage=document.getElementById('imgStage');
  var main=stage?stage.querySelector('img:not(#facePatch)'):null;
  var pt=document.getElementById('facePatch');
  if(!stage||!main) return JSON.stringify({err:'NO_STAGE'});
  if(!pt||pt.style.display==='none') return JSON.stringify({err:'NO_PATCH'});
  var mr=main.getBoundingClientRect(), pr=pt.getBoundingClientRect();
  return JSON.stringify({
    src:(main.getAttribute('src')||'').split('/').slice(-1)[0],
    nat:[main.naturalWidth,main.naturalHeight],
    rel:[+((pr.left-mr.left)/mr.width*100).toFixed(3),
         +((pr.top-mr.top)/mr.height*100).toFixed(3)],
    offset:(window.__l2FaceOffsetApplied||null),
    space:(window.__l2FaceSlotSpace||'none')});})()"""

# 取一个有 faceOffset 且有 bgVariants 的皮肤
idx = json.load(open(R + r'\Output\gallery_v2\index.json', encoding='utf-8'))
cand = None
for s in idx['ships']:
    for sk in (s.get('skins') or []):
        if sk.get('faceOffset') and sk.get('bgVariants') and sk.get('faces'):
            cand = sk['key']
            break
    if cand:
        break
print('测试皮肤（有 faceOffset + bgVariants）:', cand)

slots = json.load(open(R + r'\Output\Paintings_v2\face_slots.json', encoding='utf-8'))
sk_rec = slots.get(cand) or {}
print('slot_pct:', sk_rec.get('slot_pct'))

pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={cand}',
                          win=(1400, 900), tag='offalign')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(5)
    print('点表情:', pg.ev(PICK))
    time.sleep(1.5)
    a = pg.ev(MEASURE)
    print('[原图]', a)
    # 切无背景
    pg.ev("(function(){var b=document.querySelector('.srcbar button[data-s=\"n\"]');if(b)b.click();return 1})()")
    time.sleep(3)
    b = pg.ev(MEASURE)
    print('[无背景]', b)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass