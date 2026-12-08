"""在 paramExec.commit 的 snap() 前后对比，找出 touch_drag25 是否在 cells 里。

## 关键洞察
L13649 snap() 遍历 cells 生成快照。
但 cell 是每帧重建的（L13987 cells.clear()）。

⇒ 如果 touch_drag25 在 snap 里有 {val:0, prio:30}，
   那这一帧**必然有 put 调用**（因为 cells 每帧清空）。

我的 hook 没抓到 ⇒ hook 装错了对象。
页面内部用的是 L13626 定义的**局部 put**，不是 window.__l2ParamExecPut。

## 手段
改用「对比两帧 snap」+「临时把 P_STATE 改成别的值看 cell 是否跟着变」来定位。
更直接：读 __l2DelayDbg + 检查 stateApply 里 P_STATE 的写入点。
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

# stateApply 里所有 P_STATE 的写入点，逐个读源码
# 先看 ④ 段"跨状态量"那段（L15091 之后）
DUMP = r"""(function(){
  var o={};
  /* ④ 段的判据：_pt（pendingTargets）当前内容 */
  o.pendKeys=(function(){
    var p=window.__l2PendingTargets||{};
    var m=p['feiteliekaer_4']||{};
    return Object.keys(m);
  })();
  /* actionStatePins */
  o.pinsKeys=(function(){
    var p=window.__actionStatePinsByModel||{};
    var m=p['feiteliekaer_4']||{};
    return Object.keys(m);
  })();
  /* cells 快照里 touch_drag25 的 prio */
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    o.cell=d&&d['touch_drag25'];
  }catch(e){}
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='cellowner')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print(pg.ev(DUMP))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass