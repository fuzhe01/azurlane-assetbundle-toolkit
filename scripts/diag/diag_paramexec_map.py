"""用 Map.get 正确读 paramExec.cells，并测 put→commit 的实际写入。"""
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
  var pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  var cm=window.__l2ModelRef&&window.__l2ModelRef().internalModel.coreModel;
  var i=cm?cm.getParameterIndex('touch_drag27'):-1;
  var o={idx:i};
  o.cellsType = pe&&pe.cells? (pe.cells.constructor&&pe.cells.constructor.name):null;
  o.cellsIsMap = pe&&pe.cells instanceof Map;
  o.patchN=window.__l2RangePatchN;
  o.over=window.__l2RangeOverParams;
  if(cm&&i>=0){
    o.before={core:+cm.getParameterValueByIndex(i).toFixed(2), raw:+cm._parameterValues[i].toFixed(2)};
  }
  if(pe&&pe.put){
    try{ pe.put('touch_drag27', 5, 30); }catch(e){ o.putErr=String(e); }
    if(pe.cells instanceof Map){
      var c=pe.cells.get('touch_drag27');
      o.cellAfterPut = c? {v:c.v, prio:c.prio}:null;
    }
    try{ pe.commit&&pe.commit(); }catch(e){ o.commitErr=String(e); }
    if(cm&&i>=0){
      o.afterCommit={core:+cm.getParameterValueByIndex(i).toFixed(2), raw:+cm._parameterValues[i].toFixed(2)};
    }
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='map')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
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