"""验证贴片羽化（mask-image）是否生效。"""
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

CLICK1 = r"""(function(){var b=document.getElementById('faceBar');
if(!b) return 'NO_BAR';
var x=b.querySelector('button[data-f="1"]');
if(!x) return 'NO_BTN';
if(x.onclick) x.onclick();
return 'OK';})()"""

DISP = r"""(function(){var p=document.getElementById('facePatch');return p?p.style.display:'none';})()"""

CHECK = r"""(function(){var p=document.getElementById('facePatch');
if(!p) return JSON.stringify({err:'NO_PATCH'});
var cs=getComputedStyle(p);
var mi=(cs.maskImage||'')+'|'+(cs.webkitMaskImage||'');
return JSON.stringify({
  maskRaw:mi.slice(0,140),
  hasMask: mi.indexOf('gradient')>=0,
  display:p.style.display,
  left:p.style.left,
  top:p.style.top,
  width:p.style.width,
  height:p.style.height
});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='feather2')
try:
    time.sleep(10)
    for _ in range(30):
        r = pg.ev(CUT)
        if str(r).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(4)
    print('切 tab:', pg.ev(CUT))
    print('点表情1:', pg.ev(CLICK1))
    for _ in range(24):
        d = pg.ev(DISP)
        if str(d).strip().strip('"') == 'block':
            break
        time.sleep(0.25)
    time.sleep(0.8)
    out = pg.ev(CHECK)
    if isinstance(out, str):
        out = json.loads(out)
    print()
    for k, v in out.items():
        print(f'  {k}: {v}')
    print()
    print('  [%s] 羽化 mask 已生效' % ('PASS' if out.get('hasMask') else 'FAIL'))
    print('  [%s] 贴片可见（display=block）' % ('PASS' if out.get('display') == 'block' else 'FAIL'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass