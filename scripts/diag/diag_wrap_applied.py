"""查 wrap 是否执行：__l2TvWrap 的值 + d27 写入路径。"""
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
  var cm=window.__l2ModelRef&&window.__l2ModelRef().internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  return JSON.stringify({
    tvWrap: window.__l2TvWrap||null,
    cycleN: window.__l2TvCycleN,
    d27core: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null,
    t27: (window.__l2DragTarget||{}).touch_drag27,
    patchN: window.__l2RangePatchN,
    holdTicks: window.__l2InitOvHoldTicks,
    dragTicks: window.__l2DragTargetTicks
  });})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='wrapchk')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    for i in range(6):
        pg.ev(CLICK)
        time.sleep(1.2)
        r = pg.ev(P)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        print(f'第{i+1}次 d27core={r.get("d27core")} t27={r.get("t27")} '
              f'wrap={r.get("tvWrap")} holdTicks={r.get("holdTicks")} dragTicks={r.get("dragTicks")}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass