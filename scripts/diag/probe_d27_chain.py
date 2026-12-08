"""定位 d27 卡 3 的确切断点：链路每一环的实际值。

链路：listener → __l2DragTarget → _initOvHold → paramExec.put → commit → 直写 _parameterValues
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

CHAIN = r"""(function(){
  var o={};
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  o.noCoreClamp = window.__l2NoCoreClamp;
  o.directWriteN = window.__l2DirectWriteN||0;
  o.accumWrites = window.__l2AccumWrites||0;
  o.initOvHoldN = window.__l2InitOvHoldN;
  o.initOvHoldTicks = window.__l2InitOvHoldTicks||0;
  o.initOverrideN = window.__l2InitOverrideN;
  o.dragTarget = (window.__l2DragTarget||{}).touch_drag27;
  if(cm){
    var i=cm.getParameterIndex('touch_drag27');
    o.idx=i;
    o.coreVal = i>=0? +cm.getParameterValueByIndex(i).toFixed(3):null;
    try{ o.rawArr = i>=0? cm._parameterValues[i]: null; }catch(e){}
    try{ o.savedArr = i>=0? cm._savedParameters[i]: null; }catch(e){}
  }
  var pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(pe){
    o.peKeys=Object.keys(pe);
    try{ o.cellsD27 = pe.cells? (pe.cells['touch_drag27']||pe.cells[23]||null):null; }catch(e){}
    try{ o.getLast = pe.getLast? pe.getLast('touch_drag27'):null; }catch(e){}
  }
  return JSON.stringify(o);})()"""

SETTGT = r"""(function(v){try{
  if(typeof window.__l2SetDragTarget==='function'){window.__l2SetDragTarget('touch_drag27',v);return 'set:'+v;}
  window.__l2DragTarget=window.__l2DragTarget||Object.create(null);
  window.__l2DragTarget.touch_drag27=v; return 'raw:'+v;
}catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='chain')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print('初始链路:', pg.ev(CHAIN))
    print('\n设 target=5:', pg.ev(SETTGT.replace('__V__', '5')))
    time.sleep(2)
    print('设后链路:', pg.ev(CHAIN))
    pg.ev(SETTGT.replace('__V__', '6'))
    time.sleep(2)
    print('设6后:', pg.ev(CHAIN))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass