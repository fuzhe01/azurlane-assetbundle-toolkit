"""真人点击验证符纸：先播 idle21 让判定区进入画面，再真实点击 6/7/8。

## 关键
touch_drag6/7/8 的判定区挂在符纸道具上，静止 idle 时在画布外（NO_POINT）。
必须先播 idle21（符纸场景），判定区才进入画面可点。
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

PLAY = r"""(function(g){var s=document.getElementById('l2Motion');
if(!s) return 'NO_SEL'; s.value=g; if(s.onchange) s.onchange(); return 'OK';})()"""

# 扫全画布找判定区中心（用内部命中出口）
SCAN = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  if(!wrap) return JSON.stringify({err:'NO_WRAP'});
  var r=wrap.getBoundingClientRect();
  var found={};
  var f=window.__l2LocalHitAll;
  if(typeof f!=='function') return JSON.stringify({err:'NO_HIT',keys:Object.keys(window).filter(function(k){return /hit/i.test(k);}).slice(0,12)});
  for(var y=0;y<r.height;y+=8) for(var x=0;x<r.width;x+=8){
    var h=f(r.left+x,r.top+y);
    if(!h) continue;
    var nm=(typeof h==='string')?h:(h.name||h.id||h.draw||'');
    if(/touch_drag[678]$/i.test(nm)||/TouchDrag[678]$/i.test(nm)){
      (found[nm]=found[nm]||[]).push([x,y]);
    }
  }
  var out={};
  Object.keys(found).forEach(function(k){var a=found[k];out[k]={n:a.length,cx:a[Math.floor(a.length/2)][0]+r.left,cy:a[Math.floor(a.length/2)][1]+r.top};});
  return JSON.stringify({zones:out,rect:[r.left,r.top,r.width,r.height]});
})()"""

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var g=function(n){try{return cm?cm.getParameterValueById(n):null;}catch(e){return null;}};
  var mm=r&&r.internalModel&&r.internalModel.motionManager;
  return JSON.stringify({p163:g('Param163'),p162:g('Param162'),p164:g('Param164'),
    group:mm?mm.state.currentGroup:null,blocked:window.__l2ArmedBlocked||0});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='hit2')
try:
    time.sleep(12)
    pg.ev(CUT)
    time.sleep(10)
    print('播 idle21:', pg.ev(PLAY.replace('__G__', 'idle21').replace("'idle21'", "'idle21'")))
    time.sleep(5)
    print('状态:', pg.ev(STATE))
    sc = pg.ev(SCAN)
    if isinstance(sc, str):
        try:
            sc = json.loads(sc)
        except Exception:
            pass
    print('判定区:', json.dumps(sc, ensure_ascii=False)[:500])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass