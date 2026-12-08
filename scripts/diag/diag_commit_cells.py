"""最小验证：paramExec.cells 在每帧是否有 d27，以及 commit 是否消费它。"""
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

# 装 hook：每次 commit 前记录 cells 里有没有 d27
HOOK = r"""(function(){
  var pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe||!pe.commit) return 'NO_PE';
  if(pe.__hooked) return 'ALREADY';
  pe.__hooked=1;
  var orig=pe.commit;
  window.__commitLog=[];
  pe.commit=function(core){
    try{
      if(window.__commitLog.length<60){
        var c=pe.cells instanceof Map? pe.cells.get('touch_drag27'):null;
        window.__commitLog.push({t:Date.now(), has:c?{val:c.val,prio:c.prio}:null,
          n:pe.cells instanceof Map? pe.cells.size:-1});
      }
    }catch(e){}
    return orig(core);
  };
  return 'HOOKED';})()"""

READ = r"""(function(){
  var cm=window.__l2ModelRef&&window.__l2ModelRef().internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  var lg=(window.__commitLog||[]).slice(-6);
  return JSON.stringify({
    core: i>=0? +cm.getParameterValueByIndex(i).toFixed(2):null,
    t27: (window.__l2DragTarget||{}).touch_drag27,
    wrap: window.__l2TvWrap,
    log: lg
  });})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='commithook')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    print('hook:', pg.ev(HOOK))
    for i in range(4):
        pg.ev(CLICK)
        time.sleep(1.2)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        print(f'\n第{i+1}次 core={r.get("core")} t27={r.get("t27")} wrap={r.get("wrap")}')
        for it in (r.get('log') or [])[-4:]:
            print('   commit cells:', it.get('has'), 'n=', it.get('n'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass