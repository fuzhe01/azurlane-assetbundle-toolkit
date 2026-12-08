"""逐行诊断：为什么 d27 没进越界白名单。"""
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
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  if(!cm) return JSON.stringify({err:'NO_CORE'});
  var o={};
  var rows=(window.__l2Rows&&window.__l2Rows())||[];
  var row=null;
  for(var k=0;k<rows.length;k++){
    var p=String(rows[k].parameter||rows[k].param||'');
    if(p==='touch_drag27'){ row=rows[k]; break; }
  }
  o.rowFound=!!row;
  if(row){
    o.rowRange=row.range;
    o.rowRangeType=typeof row.range;
    o.rowRangeIsArray=Array.isArray(row.range);
    o.rowMode=row.mode;
    o.rowParam=row.parameter||row.param;
  }
  o.coreMaxExists=!!cm._parameterMaximumValues;
  o.coreMaxCtor=cm._parameterMaximumValues&&cm._parameterMaximumValues.constructor&&cm._parameterMaximumValues.constructor.name;
  o.coreMinExists=!!cm._parameterMinimumValues;
  var i=cm.getParameterIndex('touch_drag27');
  o.idx=i;
  if(i>=0){
    o.coreMaxAtI=cm._parameterMaximumValues? cm._parameterMaximumValues[i]:'NO';
    o.coreMinAtI=cm._parameterMinimumValues? cm._parameterMinimumValues[i]:'NO';
    var mp=cm._model&&cm._model.parameters;
    o.mpMaxAtI=mp&&mp.maximumValues? mp.maximumValues[i]:'NO';
    o.mpMinAtI=mp&&mp.minimumValues? mp.minimumValues[i]:'NO';
  }
  // 手工跑一遍判据
  if(row && i>=0){
    var rg=row.range;
    if(typeof rg==='string'){
      try{ rg=JSON.parse(rg.replace(/[{}]/g,'[').replace(/\}\s*$/,' ]')); }catch(e){ rg=null; }
    }
    o.parsedRange=rg;
    if(Array.isArray(rg) && rg.length>=2){
      var lo=Number(rg[0]), hi=Number(rg[1]);
      var mLo=Number(cm._parameterMinimumValues?cm._parameterMinimumValues[i]:NaN);
      var mHi=Number(cm._parameterMaximumValues?cm._parameterMaximumValues[i]:NaN);
      o.verdict={lo:lo,hi:hi,mLo:mLo,mHi:mHi,
        isFiniteAll:(isFinite(lo)&&isFinite(hi)&&isFinite(mLo)&&isFinite(mHi)),
        wider:(hi>mHi||lo<mLo)};
    }
  }
  o.refreshFn=typeof window.__l2RangePatchRefresh;
  if(typeof window.__l2RangePatchRefresh==='function'){
    o.refreshResult=window.__l2RangePatchRefresh();
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='rowdiag')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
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