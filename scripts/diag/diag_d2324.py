"""查 TouchDrag23/24 为什么点击后参数仍是 0。

## 已知
- 25 修复后能变 1
- 23/24 点击后 _on 也翻成 1，但参数仍 0
- 三者数据结构相同（ignore_action=1, type=2, mode=1）

## 差异点
23/24 的 param 是 touch_drag23/24
25 的 param 是 touch_drag25

## 要查
① 点击 (1062,359) 实际命中哪个区
② 23/24 的参数 range 与 moc3 range
③ 23/24 是否有别的写入源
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
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  /* 参数 range */
  ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(p){
    var i=cm.getParameterIndex(p);
    o[p]=i>=0?{min:+cm.getParameterMinimumValue(i).toFixed(2),
               max:+cm.getParameterMaximumValue(i).toFixed(2),
               cur:+cm.getParameterValueByIndex(i).toFixed(2)}:null;
  });
  /* 在 23 的命中点做 localHit 验证 */
  var loc=window.__L2_LOCALHIT, all=window.__L2_LOCALHITALL;
  o.hit23=loc?loc(1062,359):null;
  o.all23=all?all(1062,359):null;
  o.hit24=loc?loc(848,400):null;
  o.all24=all?all(848,400):null;
  /* STOGS 三条的状态 */
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
  o.stogs=info.filter(function(x){return /drag2[345]/.test(x.id);});
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d2324')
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