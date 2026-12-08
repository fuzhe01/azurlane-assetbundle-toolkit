"""实测引擎对 repeat 参数的 wrap/clamp 行为（绕过 display 层，直调 core）。

## 关键问题
moc3 说 touch_drag27 repeat=true。Cubism 规范：repeat 参数在 [min,max] 外应 **wrap**。
但实测 setter 读回 3（clamp）。
⇒ 要分清是 core 的 setter clamp，还是 doUpdateParameters 阶段 clamp。

## 方法
① 直写 _parameterValues=4 → 立即读（不经 update）
② 只调 core.update()（不经 motion）→ 读
③ 读 getParameterRepeats 真值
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

PROBE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  if(!r) return JSON.stringify({err:'NO_MODEL'});
  var cm=r.internalModel.coreModel;
  var idx=cm.getParameterIndex('touch_drag27');
  var o={idx:idx, steps:[]};
  // 读 repeat 真值（wasm 导出）
  try{
    var core=cm._model;   // CubismModel
    if(core && core._model && core._model.getParameterRepeats){
      o.repeats = core._model.getParameterRepeats(idx);
    }
  }catch(e){ o.repErr=String(e); }
  // ① 直写，不 update
  var arr=cm._parameterValues;
  arr[idx]=4;
  o.steps.push({phase:'direct-no-update', read:+cm.getParameterValueByIndex(idx).toFixed(3)});
  // ② 只 core.update
  try{ cm.update(); }catch(e){}
  o.steps.push({phase:'after-core-update', read:+cm.getParameterValueByIndex(idx).toFixed(3)});
  // ③ 再直写 5 + update
  arr[idx]=5;
  o.steps.push({phase:'direct5', read:+cm.getParameterValueByIndex(idx).toFixed(3)});
  try{ cm.update(); }catch(e){}
  o.steps.push({phase:'after-update5', read:+cm.getParameterValueByIndex(idx).toFixed(3)});
  // ④ setter 4
  try{ cm.setParameterValueByIndex(idx,4); }catch(e){}
  o.steps.push({phase:'setter4', read:+cm.getParameterValueByIndex(idx).toFixed(3)});
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='wrap')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(8)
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