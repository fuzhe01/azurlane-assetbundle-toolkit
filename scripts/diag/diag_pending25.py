"""查 __l2PendingTargets 里是否有 touch_drag25 = 0（P_STATE=30 的真凶）。

## 逻辑链
L14944-14963：stateApply 每帧消费 __l2PendingTargets[sk.key]
  for(const p in _pt){ const v=_pt[p]; delete _pt[p];
    paramExec.put(p, v, P_STATE); }   ← P_STATE=30

如果 _pt['touch_drag25'] = 0 常驻（每帧被重新填），
就以 30 的优先级压过 _tw 的 P_SMOOTH=20 和 else 的 P_BASE=10。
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

PEND = r"""(function(){
  var all=window.__l2PendingTargets||{};
  var mine=all['feiteliekaer_4']||null;
  var o={models:Object.keys(all), keys:mine?Object.keys(mine).length:0};
  if(mine){
    o.v25=mine['touch_drag25'];
    o.has25=Object.prototype.hasOwnProperty.call(mine,'touch_drag25');
    var d=[];
    Object.keys(mine).forEach(function(k){ if(/touch_drag/.test(k)) d.push([k,mine[k]]); });
    o.drag=d.slice(0,20);
    var p=[];
    Object.keys(mine).forEach(function(k){ if(/^Param/.test(k)) p.push([k,mine[k]]); });
    o.paramCount=p.length;
    o.param=p.slice(0,6);
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pend25')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print('dict:', pg.ev(PEND))
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(3)
    print('\nidle1 下:', pg.ev(PEND))
    time.sleep(2)
    print('\n再等 2s:', pg.ev(PEND))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass