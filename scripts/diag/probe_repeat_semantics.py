"""定死 repeat 参数语义：setter vs 直写 _parameterValues，以及 core.update 后的值。

## 背景矛盾
- moc3_param_ranges.json: touch_drag27 = {min:0, max:3, repeat:true}
- 页面注释（旧）：setter 读回 3（clamp）、直写读回 4（绕过）
- 但 repeat=true 的 Cubism 参数应 **wrap**（4 → 1），不是 clamp

## 若 wrap 成立
d27=0..5 ⇒ 实际 0,1,2,0,1,2 ⇒ 画面 1-2-3-1-2-3（与用户目视一致）
⇒ 只需让 core 收到逻辑值，**页面不需要 %3**

## 若 clamp 成立
画面停在最后一档 ⇒ 必须页面自己做 %3 驱动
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

# 精确实验：对同一参数分别用 setter / 直写，写 0..6，各读回
PROBE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  if(!r) return JSON.stringify({err:'NO_MODEL'});
  var cm=r.internalModel&&r.internalModel.coreModel;
  var idx=cm.getParameterIndex('touch_drag27');
  if(idx<0) return JSON.stringify({err:'NO_PARAM'});
  var out={idx:idx, setter:[], direct:[], afterUpdate:[]};
  // ① setter 路径
  for(var v=0;v<=6;v++){
    try{ cm.setParameterValueById('touch_drag27', v); }catch(e){}
    out.setter.push(+cm.getParameterValueByIndex(idx).toFixed(3));
  }
  // ② 直写路径
  var arr=cm._parameterValues;
  if(arr){
    for(var v2=0;v2<=6;v2++){
      arr[idx]=v2;
      out.direct.push(+cm.getParameterValueByIndex(idx).toFixed(3));
    }
  }
  // ③ 直写后跑一次 core.update，看是否被 wrap/clamp
  if(arr){
    for(var v3=0;v3<=6;v3++){
      arr[idx]=v3;
      try{ cm.update(); }catch(e){}
      out.afterUpdate.push(+cm.getParameterValueByIndex(idx).toFixed(3));
    }
  }
  // ④ 参数元信息
  try{
    var mp=cm._model&&cm._model.parameters;
    if(mp){
      var ids=mp.ids||[]; var mins=mp.minimumValues||[]; var maxs=mp.maximumValues||[];
      var defs=mp.defaultValues||[]; var reps=mp.repeatValues||mp.isRepeat||null;
      out.meta={id:ids[idx],min:mins[idx],max:maxs[idx],def:defs[idx],
                repeat:(reps&&reps[idx]!==undefined)?reps[idx]:'NO_FIELD'};
      out.metaKeys=Object.keys(mp);
    }
  }catch(e){ out.metaErr=String(e); }
  return JSON.stringify(out);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='repeat')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    r = pg.ev(PROBE)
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