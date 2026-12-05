"""直接对照 dragTarget 与 core 值：验证消费段是否真的把目标写进 core。

## 上一轮为什么误判
我包了 `__l2ParamExecRef().put`，但 0 记录 —— 该出口可能返回副本/代理，
不是内部真正在用的那个对象。**出口不等于内部引用**（§6.5 同族）。

## 本版不依赖埋点
每 100ms 采样一次 (dragTarget, core值)，看 core 是否跟随 dragTarget。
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

SAMPLE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel;
  var i27=cm.getParameterIndex('touch_drag27');
  var i26=cm.getParameterIndex('touch_drag26');
  var dt=window.__l2DragTarget||{};
  return JSON.stringify({
    core27: i27>=0? +(cm.getParameterValueByIndex(i27)).toFixed(2):null,
    core26: i26>=0? +(cm.getParameterValueByIndex(i26)).toFixed(2):null,
    tgt27: dt.touch_drag27, tgt26: dt.touch_drag26,
    ticks: window.__l2DragTargetTicks,
    ticksDelta: 0
  });
}catch(e){return 'ERR:'+e}})()
"""


def main():
    print('== dragTarget vs core 跟随性（%s）==' % SHIP)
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

        for n in range(6):
            tab.ev(DISP % (PT[0], PT[1]))
            print('\n  ── 第 %d 次点击后，每 120ms 采样 ──' % (n + 1))
            for k in range(10):
                time.sleep(0.12)
                s = tab.ev(SAMPLE)
                d = json.loads(s) if s and s != 'null' else {}
                print('    t+%.2fs core27=%-6s tgt27=%-6s core26=%-6s tgt26=%-5s ticks=%s'
                      % ((k + 1) * 0.12, d.get('core27'), d.get('tgt27'),
                         d.get('core26'), d.get('tgt26'), d.get('ticks')))
            time.sleep(0.4)
    finally:
        tab.close()


if __name__ == '__main__':
    main()
