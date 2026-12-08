"""实验：把符纸参数加入 stateParams 后，播 touch_drag8 再等回落，看是否保留。

## 目的
验证「进 state_params 就能让符纸跨动作保留」这个假设，再决定改不改数据。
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

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var mm=r&&r.internalModel&&r.internalModel.motionManager;
  var g=function(n){try{var i=cm.getParameterIndex(n);return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null;}};
  return JSON.stringify({p162:g('Param162'),p163:g('Param163'),p164:g('Param164'),
    group:mm?mm.state.currentGroup:null});})()"""

PLAY = r"""(function(g){try{window.__l2play(g);return 'OK';}catch(e){return 'ERR:'+e}})()"""

# 把符纸参数加进 stateParams（如果页面暴露了）
FORCE_STATE = r"""(function(){
  // 尝试通过 chainModel 注入
  var cm=window.__l2ChainModel&&window.__l2ChainModel();
  if(!cm) return 'NO_CHAIN';
  cm.state_params=cm.state_params||{};
  ['Param162','Param163','Param164'].forEach(function(p){
    cm.state_params[p]={kind:'action_state',source:'manual-test'};
  });
  // 重新触发 stateParams 构建
  if(window.__l2StateParamsRebuild) { window.__l2StateParamsRebuild(); return 'REBUILT'; }
  return 'INJECTED_NO_REBUILD';})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='talexp')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)

    print('=== 实验：不加 state_params（现状）===')
    print('初始:', pg.ev(STATE))
    print('播 touch_drag8:', pg.ev(PLAY.replace('__G__', 'touch_drag8')))
    time.sleep(1.0)
    print('  t+1s:', pg.ev(STATE))
    time.sleep(3.0)
    print('  t+4s（动作中）:', pg.ev(STATE))
    time.sleep(8.0)
    print('  t+12s（已回落）:', pg.ev(STATE))
    time.sleep(4.0)
    print('  t+16s:', pg.ev(STATE))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass