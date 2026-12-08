"""逐层追踪 play('idle21') 的执行：门控 → startMotion → 结果。"""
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

TRACE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m.internalModel.motionManager;
  var o={steps:[]};
  /* 1. 门控检查 */
  o.steps.push({s:'groupBefore', v:(mm.state||{}).currentGroup});
  /* 2. 直接 startMotion（绕过 play 的门控）*/
  var MP=(PIXI.live2d&&PIXI.live2d.MotionPriority)||{IDLE:1,NORMAL:2,FORCE:3};
  try{
    var r=mm.startMotion('idle21',0,MP.FORCE);
    o.steps.push({s:'startMotion', v:String(r)});
  }catch(e){ o.steps.push({s:'startMotion', v:'ERR:'+e}); }
  return JSON.stringify(o);})()"""

AFTER = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m.internalModel.motionManager;
  return JSON.stringify({
    group:(mm.state||{}).currentGroup,
    reserved:!!(mm.state&&mm.state.reserve),
    queueLen:(mm.queueManager&&mm.queueManager._motions)?mm.queueManager._motions.length:null,
    p163:(function(){try{var cm=m.internalModel.coreModel;var i=cm.getParameterIndex('Param163');
         return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null}})()
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='motiontrace')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('直接 startMotion:', pg.ev(TRACE))
    for t in (0.5, 1, 2, 3):
        time.sleep(t if t == 0.5 else 1)
        print(f'  t+{t}s:', pg.ev(AFTER))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass