"""查 pin 表里 d27 的实际值，以及 stateApply 15027 那行读的是什么。"""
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
  var as=(window.__actionStatePinsByModel||{})['feiteliekaer_4'];
  if(as){
    o.pinKeys=Object.keys(as).filter(function(k){return /drag2[67]/.test(k);});
    o.pinD27=as['touch_drag27'];
    o.pinD26=as['touch_drag26'];
    o.totalKeys=Object.keys(as).length;
  }else{ o.pin='NO_MODEL'; }
  o.constWins=window.__l2PinsConstWins||0;
  o.skipByCurve=window.__l2PinsSkipByCurve||0;
  o.natureMiss=window.__l2CurveNatureMissing||0;
  return JSON.stringify(o);})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pinval')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('点前:', pg.ev(P))
    pg.ev(CLICK)
    time.sleep(1.5)
    print('点后:', pg.ev(P))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass