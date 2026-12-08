"""查 paramExec.commit 对 d27 的写入：put 的 value 和 commit 后的实际值。"""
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
  if(cm&&i>=0){
    o.core=+cm.getParameterValueByIndex(i).toFixed(2);
    o.raw=+cm._parameterValues[i].toFixed(2);
    o.saved=cm._savedParameters? +cm._savedParameters[i].toFixed(2):null;
    o.max=cm._parameterMaximumValues? cm._parameterMaximumValues[i]:null;
  }
  o.target=(window.__l2DragTarget||{}).touch_drag27;
  o.patchN=window.__l2RangePatchN;
  if(pe){
    try{
      var cell=pe.cells&&(pe.cells['touch_drag27']);
      o.cell=cell? {v:cell.v, prio:cell.prio}:null;
    }catch(e){ o.cellErr=String(e); }
    try{ var gl=pe.getLast&&pe.getLast('touch_drag27'); o.getLast=gl? {val:gl.val,prio:gl.prio}:null; }catch(e){}
  }
  // 手工 put 一次看是否写入
  if(pe && pe.put){
    try{ pe.put('touch_drag27', 5, 30); o.putOK=true; }catch(e){ o.putErr=String(e); }
    try{ pe.commit&&pe.commit(); }catch(e){ o.commitErr=String(e); }
    if(cm&&i>=0){ o.afterPutCore=+cm.getParameterValueByIndex(i).toFixed(2);
                  o.afterPutRaw=+cm._parameterValues[i].toFixed(2); }
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pe')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    print('手工 put 5:')
    r = pg.ev(P)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1))
    time.sleep(2)
    print('\n2秒后:')
    print(pg.ev(P))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass