"""查 __l2play('idle21') 为什么没切组。

## 现象
播 idle21 后 group 仍是 "idle"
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
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var mm=m.internalModel.motionManager;
  var defs=mm.definitions||{};
  o.groupCount=Object.keys(defs).length;
  o.hasIdle21=!!defs['idle21'];
  o.idle21Count=defs['idle21']?defs['idle21'].length:0;
  /* 找所有 idle* 组 */
  o.idleGroups=Object.keys(defs).filter(function(k){return /^idle/.test(k);}).slice(0,20);
  o.totalIdle=Object.keys(defs).filter(function(k){return /^idle/.test(k);}).length;
  /* 试播 */
  var before=(mm.state||{}).currentGroup;
  var r=null;
  try{ r=window.__l2play('idle21'); }catch(e){ r='ERR:'+e; }
  o.playRet=r;
  o.beforeGroup=before;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='playdiag')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(DIAG)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1))
    time.sleep(2)
    print('\n2秒后 group:', pg.ev("(function(){var m=window.__l2ModelRef();return m&&m.internalModel.motionManager.state.currentGroup})()"))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass