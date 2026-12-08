"""最新页面复验：d27 点击后 core 能否越过 3（钳位是否已彻底删除）。

用 cdp_helper（前面验证过它能正常切 live2d tab），不用 cdp_tab。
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

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  if(!r) return JSON.stringify({err:'NO_MODEL'});
  var cm=r.internalModel&&r.internalModel.coreModel;
  var o={};
  ['touch_drag27','touch_drag26'].forEach(function(p){
    try{ var i=cm.getParameterIndex(p); o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null; }
    catch(e){ o[p]='ERR'; }
  });
  var t=window.__l2DragTarget||{};
  o.t27=t.touch_drag27; o.t26=t.touch_drag26;
  o.clamp=window.__l2Moc3Clamp||0;
  o.group=(r.internalModel.motionManager.state||{}).currentGroup;
  return JSON.stringify(o);})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='clamp2')
try:
    time.sleep(12)
    for _ in range(30):
        r = pg.ev(CUT)
        if str(r).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    print('切 tab:', r)
    time.sleep(10)
    print('初始:', pg.ev(STATE))
    for i in range(6):
        pg.ev(CLICK)
        time.sleep(1.2)
        print(f'  第{i+1}次:', pg.ev(STATE))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass