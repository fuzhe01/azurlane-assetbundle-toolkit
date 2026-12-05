"""查 touch_drag27 的 paramExec 优先级竞争：谁把 P_REL(26) 压掉了。

## 现象
dragTarget = {"touch_drag27": 4}，但 core 里 touch_drag27 = 3
⇒ 消费段每帧 put(_k3, 4, P_REL=26)，但最终写入 core 的值是 3
⇒ 有一个**更高优先级**的写者覆盖了它

## 优先级表（index.html 注释）
  40 costumePin   玩家装扮操作
  30 statePin     动作明确表态过的跨状态量
  26 P_REL        拖动/listener 目标
  20 smoothTw     平滑过渡
  10 P_BASE       基础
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

# 埋 paramExec.put，记录 touch_drag27 的所有写入
WRAP = r"""
(function(){try{
  window.__put27=[];
  var pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe||typeof pe.put!=='function') return 'no paramExec';
  if(pe.put.__w27) return 'already';
  var o=pe.put;
  pe.put=function(pid,v,prio){
    if(String(pid)==='touch_drag27'){
      if(window.__put27.length<200) window.__put27.push({v:+Number(v).toFixed(2), prio:prio});
    }
    return o.apply(pe,arguments);
  };
  pe.put.__w27=1;
  return 'wrapped';
}catch(e){return 'ERR:'+e}})()
"""

STATE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel;
  var i=cm.getParameterIndex('touch_drag27');
  return JSON.stringify({
    core: i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2):null,
    tgt: (window.__l2DragTarget||{}).touch_drag27,
    puts: (window.__put27||[]).slice(-14)
  });
}catch(e){return 'ERR:'+e}})()
"""


def main():
    print('== touch_drag27 写入竞争取证（%s）==' % SHIP)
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
        print('  paramExec 埋点:', tab.ev(WRAP))
        print('  起点:', tab.ev(STATE))

        for i in range(6):
            tab.ev("(function(){window.__put27=[];return 1})()")
            tab.ev(DISP % (PT[0], PT[1]))
            time.sleep(1.0)
            d = json.loads(tab.ev(STATE) or '{}')
            puts = d.get('puts') or []
            byp = {}
            for p in puts:
                byp[p['prio']] = byp.get(p['prio'], [])
                byp[p['prio']].append(p['v'])
            print('\n  第 %d 次: core=%s tgt=%s' % (i + 1, d.get('core'), d.get('tgt')))
            print('    按优先级分组的写入值: %s' % json.dumps(byp))
            print('    末 14 条: %s' % json.dumps(puts))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
