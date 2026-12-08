"""给 stateApply 的 touch_drag25 分支加一次性日志。

## 做法
用 __l2ParamExecPut 的 hook 已经证明 put 从未被调用。
⇒ 说明 stateApply 的 for 循环里，touch_drag25 那条**走不到 put 那行**。

可能：
① t._costumeOwned=true ⇒ L14975 continue（但 info 显示 owned=false）
② t._tw 存在 ⇒ 走 _tw 分支，_act=false ⇒ L14990 不 put
③ else 分支 _com.active=false ⇒ L15086 不 put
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

# 关键：读 __l2CommitTotal 增量 + __l2SmoothPinSkip + __l2CostumeActiveDbg
DIAG = r"""(function(){
  var o={};
  ['__l2CommitTotal','__l2SkipRedundant','__l2SmoothPinSkip','__l2StatePinDropped',
   '__l2CostumeDropped','__l2DelayDbg','__l2ModeToBlend'].forEach(function(k){
    try{
      var v=window[k];
      o[k]=(typeof v==='function')?'fn':(typeof v==='object'?JSON.stringify(v).slice(0,300):v);
    }catch(e){ o[k]='ERR'; }
  });
  /* inAction 相关 */
  o.group=(function(){
    try{ var m=window.__l2ModelRef();
      return m?m.internalModel.motionManager.state.currentGroup:null; }catch(e){return null}
  })();
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='branchlog')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass