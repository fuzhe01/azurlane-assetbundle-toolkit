"""精确验证：页面 transform 补偿 vs SIFT 理论值。

## 不用肤色中心（它对有背景/无背景两图不可比）
## 直接验证 transform：
   理论 Δx = -tx * (显示宽/natural原图) * s
   页面实际 transform 里的 x
   两者应相等
"""
import io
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

STATE = r"""(function(){
  var m=document.querySelector('#imgStage img:not(#facePatch)');
  if(!m) return JSON.stringify({err:'NO_IMG'});
  var cs=getComputedStyle(m);
  var r=m.getBoundingClientRect();
  return JSON.stringify({
    src:(m.getAttribute('src')||'').split('/').slice(-2).join('/'),
    natural:[m.naturalWidth,m.naturalHeight],
    styleWH:[m.style.width,m.style.height],
    cssWH:[cs.width,cs.height],
    tf:m.style.transform,
    rect:[Math.round(r.left*10)/10,Math.round(r.top*10)/10,
          Math.round(r.width*10)/10,Math.round(r.height*10)/10]
  });})()"""

SWITCH = r"""(function(sel){
  var b=document.querySelector('.srcbar button[data-s="'+sel+'"]');
  if(!b) return 'NO_BTN:'+sel;
  b.onclick ? b.onclick() : b.click();
  return 'OK';})()"""

idx = json.load(io.open(R + r'\Output\gallery_v2\index.json', encoding='utf-8'))
skmap = {}
for s in idx.get('ships') or []:
    for sk in (s.get('skins') or []):
        if sk.get('bgVariants'):
            skmap[str(sk['key'])] = sk

for ship in ('ougen_8', 'feiteliekaer_3'):
    sk = skmap.get(ship)
    a = sk['bgVariants'][0]['align'] if sk else None
    pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={ship}',
                              win=(1400, 900), tag='tf_' + ship)
    try:
        time.sleep(10)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
                break
            time.sleep(0.5)
        time.sleep(4)
        print(f'\n=== {ship} ===')
        print(f'  SIFT align: scale={a["scale"]:.5f} tx={a["tx"]:.1f} ty={a["ty"]:.1f} corr={a["corr"]}')
        s0 = pg.ev(STATE)
        print(f'  [原图] {s0}')
        pg.ev(SWITCH.replace('__SEL__', '"n"').replace('(sel)', '(sel)'))
        time.sleep(3)
        s1 = pg.ev(STATE)
        print(f'  [无背景] {s1}')
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass