import json
import sys
import time
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

P = r"""(function(){
  var r=window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();
  var cm=window.__l2ModelRef&&window.__l2ModelRef().internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  return JSON.stringify({
    refresh:r,
    over:window.__l2RangeOverParams,
    n:window.__l2RangePatchN,
    idx:i,
    d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='ovp2')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print(pg.ev(P))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass