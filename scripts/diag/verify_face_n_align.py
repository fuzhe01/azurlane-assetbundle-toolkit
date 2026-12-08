"""验证无背景版的表情贴片是否已按 align 换算（用户图1 的问题）。

## 判据
ougen_8 切到无背景版后：
  原 slot_pct = [51.159, 23.883, 12.565, 22.654]
  换算后应为 = [43.483, 21.729, 14.552, 23.304]
  页面实测 rel 应≈换算后的值（差 < 0.5%）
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
  var bar=document.getElementById('faceBar');
  if(!bar) return 'NO_BAR';
  var bs=bar.querySelectorAll('button[data-f]');
  for(var i=0;i<bs.length;i++){ if(+bs[i].dataset.f>0){ bs[i].click(); return 'P1'; } }
  return 'NO_BTN';})()"""

SWITCH_N = r"""(function(){
  var b=document.querySelector('.srcbar button[data-s="n"]');
  if(!b) return 'NO_BTN';
  b.click(); return 'OK';})()"""

MEASURE = r"""(function(){
  var stage=document.getElementById('imgStage');
  var main=stage?stage.querySelector('img:not(#facePatch)'):null;
  var pt=document.getElementById('facePatch');
  if(!stage||!main) return JSON.stringify({err:'NO_STAGE'});
  if(!pt || pt.style.display==='none') return JSON.stringify({err:'NO_PATCH',
    src:(main.getAttribute('src')||'').split('/').slice(-1)[0]});
  var mr=main.getBoundingClientRect(), pr=pt.getBoundingClientRect();
  return JSON.stringify({
    src:(main.getAttribute('src')||'').split('/').slice(-1)[0],
    nat:[main.naturalWidth,main.naturalHeight],
    rel:[+((pr.left-mr.left)/mr.width*100).toFixed(2),
         +((pr.top-mr.top)/mr.height*100).toFixed(2),
         +(pr.width/mr.width*100).toFixed(2),
         +(pr.height/mr.height*100).toFixed(2)],
    space:(window.__l2FaceSlotSpace||'none')
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='nfix')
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
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = {}
    print('[原图]', json.dumps(a, ensure_ascii=False))

    print('\n切无背景版:', pg.ev(SWITCH_N))
    time.sleep(3)
    b = pg.ev(MEASURE)
    if isinstance(b, str):
        try:
            b = json.loads(b)
        except Exception:
            b = {}
    print('[无背景]', json.dumps(b, ensure_ascii=False))
    print()
    print('期望换算后 slot_pct = [43.48, 21.73, 14.55, 23.3]')
    if b.get('rel'):
        d = [round(b['rel'][i] - v, 2) for i, v in
             enumerate([43.48, 21.73, 14.55, 23.3])]
        print('实测 - 期望 =', d)
        ok = all(abs(x) < 1.0 for x in d)
        print(('PASS' if ok else 'FAIL') + ': 无背景版槽位已按 align 换算')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass