"""给 paramExec.put 打桩：抓 touch_drag25 的所有 put 调用。

## 手法
paramExec 是闭包对象，但它挂在 window 上吗？先找出口。
若无出口，改为 hook STOGS 数组（Proxy）或 hook stateApply 本身。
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

FIND = r"""(function(){
  var ks=Object.keys(window).filter(function(k){
    return /paramExec|execDump|execPut/i.test(k);
  });
  var o={exports:ks};
  o.peType=typeof window.__l2ParamExec;
  o.dumpType=typeof window.__l2ExecDump;
  /* 试试 __l2ExecDump 返回的对象里有没有 put */
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    if(d){ o.dumpKeys=Object.keys(d).slice(0,15); o.hasPut=typeof d.put; }
  }catch(e){ o.e=String(e).slice(0,80); }
  /* phase：找 paramExec 的公开出口 */
  ['__l2ExecPut','__l2Put','__paramExec'].forEach(function(k){
    o[k]=typeof window[k];
  });
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pefind')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print(pg.ev(FIND))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass