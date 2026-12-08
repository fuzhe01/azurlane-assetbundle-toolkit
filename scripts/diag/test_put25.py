"""用 __l2ParamExecPut 直接测试 put 是否能把 touch_drag25 写进 core。

## 判据
若手动 put(touch_drag25, 1, P_SMOOTH=20) 能让 core 变 1
⇒ paramExec 链路正常，问题在 stateApply 没调用 put
若手动 put 也无效
⇒ paramExec/commit 链路本身有问题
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

TEST = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var ix=cm.getParameterIndex('touch_drag25');
  var out={};
  out.before=ix>=0?+cm.getParameterValueByIndex(ix).toFixed(3):null;
  out.putFn=typeof window.__l2ParamExecPut;
  out.refFn=typeof window.__l2ParamExecRef;
  /* ① 直接写 core 对照 */
  try{
    cm._parameterValues[ix]=1;
    out.directWrite=+cm.getParameterValueByIndex(ix).toFixed(3);
    cm._parameterValues[ix]=0;
  }catch(e){ out.directErr=String(e).slice(0,60); }
  /* ② 用 paramExec.put */
  if(typeof window.__l2ParamExecPut==='function'){
    try{
      window.__l2ParamExecPut('touch_drag25', 1, 20);   /* P_SMOOTH=20 */
      out.putCalled=true;
    }catch(e){ out.putErr=String(e).slice(0,80); }
  }
  return JSON.stringify(out);})()"""

AFTER = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var ix=cm.getParameterIndex('touch_drag25');
  var o={v:ix>=0?+cm.getParameterValueByIndex(ix).toFixed(3):null};
  try{
    var f=window.__l2ExecDump;
    var d=f&&f();
    o.cell=d&&d['touch_drag25'];
  }catch(e){}
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='puttest')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('测试:', pg.ev(TEST))
    for i in range(6):
        time.sleep(0.2)
        print(f'  +{(i+1)*0.2:.1f}s:', pg.ev(AFTER))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass