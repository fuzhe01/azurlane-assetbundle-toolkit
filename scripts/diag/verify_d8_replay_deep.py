"""判定区8 重播的**真判据**：动作是否从第 0 帧重新开始。

## 为什么之前的探针不算
`play('touch_drag8')` 返回 true 且 group 停在 touch_drag8 —— 这只能说明「没被门控拦」，
不能证明「真的重播了」。真源 `startMotion` 在**同组重播**时会：
  · 把 `currentStartTime` 重置为当前时间
  · 帧计数从 0 重新走

## 判据（读载荷不读状态标签）
连续两次 `motionManager.state` 快照，比较：
  `currentStartTime` 是否**变大**（说明重新开始）
  或 `currentLoop` / 内部帧索引是否归零
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
       'if(c.dataset&&c.dataset.k==="live2d"){'
       'if(!c.classList.contains("on"))c.click();return "OK";}}return "NO";})()')

PROBE = ('(function(){var f=window.__L2_SCREENOF;if(typeof f!=="function")return false;'
         'var ns=["TouchDrag23","TouchDrag25","TouchHead","TouchBody"];'
         'for(var i=0;i<ns.length;i++){try{var s=f(ns[i]);if(s&&s.cx!==undefined)return true;}'
         'catch(e){}}return false;})()')

# 读 motionManager 的深度状态
DEEP = r"""(function(){
  var o={};
  try{
    var m=window.__l2ModelRef();
    var mm=m.internalModel.motionManager;
    var st=mm.state||{};
    o.group=String(st.currentGroup||'');
    o.idx=st.currentIndex;
    o.startTime=st.currentStartTime;
    o.priority=st.currentPriority;
    /* 当前动作的内部帧位置（pixi-live2d-display 内部） */
    var im=m.internalModel;
    o.modelTime=(im.motionManager._model&&im.motionManager._model.motionManager)?
      null:null;
    /* 尝试读 cubism 内部的 motion 时间 */
    try{
      var cm=im.coreModel;
      o.paramTime=null;
    }catch(e){}
    /* motion 实例上的时间 */
    try{
      var mo=mm._motions;
      if(mo&&mo.length){ o.motionCount=mo.length; }
    }catch(e){}
  }catch(e){ o.err=String(e).slice(0,80); }
  return JSON.stringify(o);
})()"""

PLAY8 = r"""(function(){
  try{
    var r=window.__l2play?window.__l2play('touch_drag8'):null;
    return JSON.stringify({ret:String(r)});
  }catch(e){ return JSON.stringify({err:String(e).slice(0,80)}); }
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8replay')
try:
    time.sleep(20)
    pg.ev(CUT)
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(3)

    print('=== 初始 ===')
    print(' ', pg.ev(DEEP))

    print('\n=== 连续播 touch_drag8（每次间隔 1.5s，动作 4.8s）===')
    prev = None
    for i in range(1, 6):
        r = pg.ev(PLAY8)
        time.sleep(0.25)
        d = pg.ev(DEEP)
        if isinstance(d, str):
            try:
                d = json.loads(d)
            except Exception:
                d = {}
        same_grp = (d.get('group') == 'touch_drag8')
        restarted = (prev is not None
                     and d.get('startTime') is not None
                     and prev.get('startTime') is not None
                     and d['startTime'] > prev['startTime'])
        print(f'\n第 {i} 次 play: {r}')
        print(f'  group={d.get("group")} idx={d.get("idx")} '
              f'startTime={d.get("startTime")} priority={d.get("priority")}')
        print(f'  同组={same_grp}  startTime 变大(真重播)={restarted}')
        prev = d
        time.sleep(1.5)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass