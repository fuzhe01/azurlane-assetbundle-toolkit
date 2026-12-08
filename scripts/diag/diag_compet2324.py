"""查 touch_drag23/24 是否被 _listenerApplyFor 或 __l2DragTarget 竞争写入。"""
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
  var dt=window.__l2DragTarget||{};
  o.dragTargets=Object.keys(dt).filter(function(k){return /drag2[345]/.test(k);})
    .map(function(k){return [k,dt[k]];});
  /* 这三条在 state_set_by_group 里吗 */
  try{
    var cm=window.__l2ChainModel&&window.__l2ChainModel();
    if(cm){
      var sbg=cm.state_set_by_group||{};
      o.sbgHas={};
      ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(p){
        var hit=[];
        for(var g in sbg){ if(sbg[g] && sbg[g][p]!==undefined) hit.push([g,sbg[g][p]]); }
        o.sbgHas[p]=hit.slice(0,5);
      });
      /* state_params */
      var sp=cm.state_params||{};
      o.spHas={};
      ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(p){
        o.spHas[p]=!!sp[p];
      });
    }
  }catch(e){ o.e1=String(e).slice(0,80); }
  /* _initOvHold 里有没有它们（通过 initOverrideN 间接看） */
  o.initOvHoldN=window.__l2InitOvHoldN;
  o.initOverrideN=window.__l2InitOverrideN;
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='compet23')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass