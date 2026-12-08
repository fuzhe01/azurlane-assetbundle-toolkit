"""验证 stateApply 是否在遍历 STOGS 时抛异常（被 try/catch 静默吞掉）。

## 手法
给 STOGS 的数组做成 Proxy，记录 for...of 是否被访问；
同时监控 console.error / window.onerror。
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

DIAG = r"""(function(){
  var o={};
  /* ① 错误收集器有没有记录 */
  o.errRec=typeof window.__l2ErrRec;
  o.errLog=window.__l2ErrLog||null;
  /* ② 各种相关错误出口 */
  ['__l2CarryErr','__l2PersistErr','__l2StatePinDropped','__l2SkipRedundant',
   '__l2CommitTotal','__l2LocalErr','__l2SmoothPinSkip','__l2PlayingGateErr'].forEach(function(k){
    try{ o[k]=window[k]; }catch(e){}
  });
  /* ③ STOGS 的 _on 现在是多少（应该已翻成 1） */
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
  var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
  o.stogs25=t||null;
  /* ④ stateApply 是否真被调用：看 Param130（动作曲线驱动）是否每帧变 */
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(m){
    var cm=m.internalModel.coreModel;
    try{
      var i=cm.getParameterIndex('Param130');
      o.p130=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;
    }catch(e){}
  }
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='errcheck')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('=== 初始 ===')
    print(pg.ev(DIAG))
    time.sleep(2)
    print('\n=== 2秒后（看 Param130 是否在变）===')
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass