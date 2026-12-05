"""查消费段为何不执行：__l2DragTargetTicks 是否增长 / err 是什么。

## 现象
paramExec.put 零调用 ⇒ 消费段（L14171-14188）整段没跑
但 L14186 会写 `__l2DragTargetTicks` ⇒ 读它就知道跑没跑
"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
PT = [1022, 402]

DISP = r"""(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';}catch(e){return 'ERR:'+e}})(%d,%d)"""

PROBE = r"""
(function(){try{
  return JSON.stringify({
    ticks: window.__l2DragTargetTicks,
    err: window.__l2DragTargetErr,
    initErr: window.__l2InitOverrideErr,
    initTicks: window.__l2InitOvHoldTicks,
    paramExecOk: typeof (window.__l2ParamExecRef&&window.__l2ParamExecRef),
    dragTarget: JSON.parse(JSON.stringify(window.__l2DragTarget||{})),
    hasParamExec: !!window.__l2ParamExecRef,
    peRef: (function(){try{var p=window.__l2ParamExecRef&&window.__l2ParamExecRef();
      return p? 'obj, put='+(typeof p.put) : 'null';}catch(e){return 'ERR:'+e}})()
  });
}catch(e){return 'ERR:'+e}})()
"""


def main():
    print('== 消费段执行状态（%s）==' % SHIP)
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

        print('  点击前:', tab.ev(PROBE))
        tab.ev(DISP % (PT[0], PT[1]))
        time.sleep(1.2)
        print()
        print('  点 1 次后:', tab.ev(PROBE))
        tab.ev(DISP % (PT[0], PT[1]))
        time.sleep(1.2)
        print()
        print('  点 2 次后:', tab.ev(PROBE))
        time.sleep(1.5)
        print()
        print('  静置 1.5s 后:', tab.ev(PROBE))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
