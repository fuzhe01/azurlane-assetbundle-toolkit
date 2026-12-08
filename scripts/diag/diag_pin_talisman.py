"""查 captureActionState 是否把符纸末值写进 pin 表。

## 数据侧已就绪
motion_chain.state_set_by_group:
  touch_drag6 → Param163=1
  touch_drag7 → Param162=1, Param163=1
  touch_drag8 → Param162/163/164=1

## 要查
① 页面读到的 chainModel.state_set_by_group 是否含这些
② captureActionState('touch_drag6') 是否写进 pins
③ 回落时 pins 是否被清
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
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

DIAG = r"""(function(){
  var o={};
  var cm=window.__l2ChainModel&&window.__l2ChainModel();
  if(!cm) return JSON.stringify({err:'NO_CHAIN'});
  var sbg=cm.state_set_by_group||{};
  o.sbgCount=Object.keys(sbg).length;
  ['touch_drag6','touch_drag7','touch_drag8'].forEach(function(g){
    var v=sbg[g]||null;
    o['sbg_'+g]=v?{n:Object.keys(v).length,
      fp:Object.keys(v).filter(function(k){return /^Param16[234]$/.test(k);})
        .reduce(function(a,k){a[k]=v[k];return a;},{})}:null;
  });
  /* pin 表 */
  var as=(window.__actionStatePinsByModel||{})['feiteliekaer_4']||{};
  o.pinKeys=Object.keys(as).filter(function(k){return /^Param16[234]$/.test(k);});
  o.pinVals=o.pinKeys.reduce(function(a,k){a[k]=as[k];return a;},{});
  /* stateParams 是否含符纸 */
  var sp=cm.state_params||{};
  o.spHas=Object.keys(sp).filter(function(k){return /^Param16[234]$/.test(k);});
  /* captureActionState 是否暴露 */
  o.captureFn=typeof window.__l2CaptureActionState;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pindbg')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(DIAG)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass