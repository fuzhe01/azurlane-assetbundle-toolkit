"""刷新白名单后再点，验证 d27 能否越 3。"""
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

REFRESH = "(function(){return window.__l2RangePatchRefresh?window.__l2RangePatchRefresh():'NO_FN';})()"

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  return JSON.stringify({
    d27: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null,
    raw: i>=0&&cm._parameterValues? +cm._parameterValues[i].toFixed(2):null,
    t27: (window.__l2DragTarget||{}).touch_drag27,
    patchN: window.__l2RangePatchN
  });})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='afterrefresh')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('刷新白名单:', pg.ev(REFRESH))
    time.sleep(1)
    print('刷新后:', pg.ev(STATE))
    for i in range(6):
        pg.ev(CLICK)
        time.sleep(1.2)
        print(f'  第{i+1}次:', pg.ev(STATE))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass