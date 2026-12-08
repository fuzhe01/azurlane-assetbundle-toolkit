"""查 _model.parameters 的真实结构与取值。"""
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
  o.coreKeys=Object.keys(cm).slice(0,25);
  var mp=cm._model&&cm._model.parameters;
  o.mpExists=!!mp;
  if(mp){
    o.mpKeys=Object.keys(mp);
    o.mpCount=mp.count;
    o.idsIsArray=Array.isArray(mp.ids);
    o.idsCtor=mp.ids&&mp.ids.constructor&&mp.ids.constructor.name;
    o.maxCtor=mp.maximumValues&&mp.maximumValues.constructor&&mp.maximumValues.constructor.name;
    var i=cm.getParameterIndex('touch_drag27');
    o.idx=i;
    if(i>=0){
      o.idAtIdx=mp.ids? String(mp.ids[i]):null;
      o.maxAtIdx=mp.maximumValues? mp.maximumValues[i]:null;
      o.minAtIdx=mp.minimumValues? mp.minimumValues[i]:null;
    }
    // 直接在 ids 里找
    if(mp.ids){
      var j=-1;
      for(var k=0;k<mp.ids.length;k++){ if(String(mp.ids[k])==='touch_drag27'){j=k;break;} }
      o.idsFindIdx=j;
    }
  }
  // 也看 cm 自己的 parameters 访问器
  try{ o.cmParamCount=cm.getParameterCount(); }catch(e){}
  try{ o.cmParamId0=cm.getParameterId? cm.getParameterId(23):null; }catch(e){ o.pidErr=String(e); }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='struct')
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