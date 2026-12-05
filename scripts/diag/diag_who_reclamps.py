"""查 touch_drag27 在直写之后被谁钳回 3。

## 已证
· paramExec.commit 已改成直写 `_parameterValues[idx]`
· 但真实点击后 core 仍是 3
⇒ 直写发生在 commit（afterMotionUpdate），之后还有东西把它改回 3

## 一帧的写入顺序（§12）
  saveParameters → 动作曲线 → commit → loadParameters?

## 做法
在 `_parameterValues` 上加 Proxy 不现实（TypedArray）。
改为：commit 后立刻标脏，再在多个 tick 点采样，看它何时被改回 3。
同时挂 `saveParameters` / `loadParameters` 的调用计数。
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

# 埋：saveParameters / loadParameters 调用计数 + 每次 load 时 p27 的值
HOOK = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'no model';
  var core=m.internalModel.coreModel;
  window.__snapLog={save:0, load:0, loadVals:[], saveVals:[]};
  var i=core.getParameterIndex('touch_drag27');
  if(i<0) return 'no param';

  if(!core.saveParameters.__hooked){
    var o1=core.saveParameters.bind(core);
    core.saveParameters=function(){
      window.__snapLog.save++;
      var v=core._parameterValues? core._parameterValues[i] : null;
      if(window.__snapLog.saveVals.length<30) window.__snapLog.saveVals.push(+Number(v).toFixed(2));
      return o1.apply(core,arguments);
    };
    core.saveParameters.__hooked=1;
  }
  if(!core.loadParameters.__hooked){
    var o2=core.loadParameters.bind(core);
    core.loadParameters=function(){
      window.__snapLog.load++;
      var v=core._parameterValues? core._parameterValues[i] : null;
      if(window.__snapLog.loadVals.length<30) window.__snapLog.loadVals.push(+Number(v).toFixed(2));
      return o2.apply(core,arguments);
    };
    core.loadParameters.__hooked=1;
  }
  return 'hooked';
}catch(e){return 'ERR:'+e}})()
"""

SAMPLE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); var core=m.internalModel.coreModel;
  var i=core.getParameterIndex('touch_drag27');
  return JSON.stringify({
    arr: core._parameterValues? +Number(core._parameterValues[i]).toFixed(2):null,
    cur: +core.getParameterValueByIndex(i).toFixed(2),
    dirN: window.__l2DirectWriteN||0,
    snap: window.__snapLog||null
  });
}catch(e){return 'ERR:'+e}})()
"""

DISP = r"""(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';}catch(e){return 'ERR:'+e}})(%d,%d)"""


def main():
    print('== touch_drag27 被谁钳回（%s）==' % SHIP)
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
        print('  hook:', tab.ev(HOOK))
        print('  起点:', tab.ev(SAMPLE))

        for n in range(4):
            tab.ev(DISP % (1022, 402))
            print('\n  ── 第 %d 次点击后每 100ms ──' % (n + 1))
            for k in range(8):
                time.sleep(0.1)
                s = tab.ev(SAMPLE)
                d = json.loads(s) if s and s.startswith('{') else {}
                snap = d.get('snap') or {}
                print('    t+%.1fs arr=%-6s cur=%-6s dirN=%-5s save=%-4s load=%-4s'
                      % ((k + 1) * 0.1, d.get('arr'), d.get('cur'), d.get('dirN'),
                         snap.get('save'), snap.get('load')))
            time.sleep(0.3)
        print('\n  最终 snapLog:', str(tab.ev('JSON.stringify(window.__snapLog||null)'))[:400])
    finally:
        tab.close()


if __name__ == '__main__':
    main()
