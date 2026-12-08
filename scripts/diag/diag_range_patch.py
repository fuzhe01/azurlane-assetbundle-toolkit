"""诊断反 clamp 补丁为何未生效。"""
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
  o.patchN = window.__l2RangePatchN;
  o.overParams = (window.__l2RangeOverParams||[]).slice(0,20);
  o.patchErr = window.__l2RangePatchErr||null;
  o.patchFatal = window.__l2RangePatchFatal||null;
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  o.patched = cm? !!cm.__l2RangePatched : null;
  o.hasRows = typeof window.__l2Rows==='function';
  if(o.hasRows){
    try{ var rows=window.__l2Rows()||[]; o.rowsN=rows.length;
      var d27=rows.filter(function(x){return String(x.parameter||x.param||'')==='touch_drag27';});
      o.d27row = d27.length? {range:d27[0].range, mode:d27[0].mode, type:d27[0].type,
                              start_value:d27[0].start_value} : null;
    }catch(e){ o.rowsErr=String(e); }
  }
  if(cm && cm._model && cm._model.parameters){
    var ids=cm._model.parameters.ids, maxs=cm._model.parameters.maximumValues,
        mins=cm._model.parameters.minimumValues;
    var i=ids.indexOf('touch_drag27');
    o.moc3 = i>=0? {min:mins[i], max:maxs[i], idx:i} : 'NOT_FOUND';
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pdiag')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(DIAG)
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