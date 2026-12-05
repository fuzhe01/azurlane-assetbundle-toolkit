"""确认 dragTarget 的值 vs 最终写进 core 的值（定位断点在哪一步）。"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
PT = [1022, 402]

DISP = r"""(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';}catch(e){return 'ERR:'+e}})(%d,%d)"""

SNAP = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  return JSON.stringify({
    tgt:(window.__l2DragTarget||{}).touch_drag27,
    arr:+Number(cm._parameterValues[i]).toFixed(2),
    cur:+cm.getParameterValueByIndex(i).toFixed(2),
    aw:window.__l2AccumWrites||0,
    dirN:window.__l2DirectWriteN||0,
    noClamp:window.__l2NoCoreClamp
  });
}catch(e){return 'ERR:'+e}})()
"""

tab = Tab(URL)
try:
    for _ in range(90):
        if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "return m?1:0})()") == 1:
            break
        time.sleep(0.5)
    time.sleep(2.5)
    tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
    time.sleep(3.5)
    print('  起点:', tab.ev(SNAP))
    for i in range(6):
        tab.ev(DISP % (PT[0], PT[1]))
        time.sleep(1.0)
        print('  第 %d 次: %s' % (i + 1, tab.ev(SNAP)))
finally:
    tab.close()
