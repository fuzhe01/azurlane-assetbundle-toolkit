"""验证 _isAccumParam 对 d27 的判定，以及 pin 表里 d27 的实际值。"""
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

P = r"""(function(){
  var o={};
  o.fnExists = typeof window.__l2IsAccumParam;
  if(o.fnExists==='function'){ o.verdict=window.__l2IsAccumParam('touch_drag27','feiteliekaer_4'); }
  // 找 rows 里 d27 的 listener_data
  var rows=(window.__l2Rows&&window.__l2Rows())||[];
  for(var i=0;i<rows.length;i++){
    var pn=String(rows[i].parameter||rows[i].param||'');
    if(pn==='touch_drag27'){ o.rowListener=rows[i].listener_data; break; }
  }
  // pin 表里有没有 d27
  var as=(window.__actionStatePinsByModel||{})['feiteliekaer_4'];
  o.pinHasD27 = as? (as['touch_drag27']!==undefined? as['touch_drag27']:'ABSENT'):'NO_MODEL';
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='accum')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(P)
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