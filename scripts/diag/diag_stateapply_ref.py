"""验证 stateApply 遍历的 STOGS 与 toggleState 改的 STOGS 是否同一个数组。

## 已知
- toggleState 执行了（_on: 0→1，_tw 建立）
- stateApply 的 _tw 分支没执行（core 恒 0）
- __stateTogglesInfo（读 STOGS）显示 hasTw=true

## 怀疑
stateApply 里 `for(const t of STOGS)` 遍历的是**另一个闭包**的 STOGS；
或者 stateApply 根本没被调用（被某个门控整段跳过）。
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

# 找 stateApply 的调用点与门控
DIAG = r"""(function(){
  var o={};
  /* stateApply 是否暴露 */
  var ks=Object.keys(window).filter(function(k){return /stateApply|StateApply/i.test(k);});
  o.exports=ks;
  /* 有没有开关关掉它 */
  o.noStatePin=window.__l2NoStatePin;
  o.freeze=window.__l2Freeze;
  /* STOGS 引用是否唯一（通过 info 与 twDbg 交叉） */
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():null;
    o.infoLen=info?info.length:0;
    if(info){
      var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
      o.info25=t||null;
    }
  }catch(e){ o.e1=String(e).slice(0,80); }
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='stogsref')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print('诊断:', pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass