"""核实审核员的第二个 P0 指控：「只换取值源、压制关系没变」。

## 审核员的推理
```
_useSt2? _st2v : ... 之后 _pr2 仍是 P_STATE(30)
⇒ 「STOGS 优先」只换了取值源，压制关系没变
⇒ P_BASE 依旧写不进
⇒ 基线时 cell 是 {val:0,prio:30} 而 t._on=0 ⇒ 行为与修前完全一样
```

## 这个推理的问题
它假设「`_initOvHold` 里的值与 `t._on` 无关、总是 0」。
如果 `_initOvHold` 这条也写 `t._on`（同一个值），那么：
  `_initOvHold` 用 prio=30 写 `t._on`
  `stateApply` 用 prio=10 写 `t._on`
  ⇒ 两条写同一个值，谁赢都一样 ⇒ **行为正确**
这跟「压制关系」无关 —— 关键是「被压的那条写的值是否被上面那条覆盖成错的」。

## 本脚本（判据：改值源前后 cell.val 是否跟随 _on）
① 点击 → `_on` 翻 1 → 看 cell.val 是否也变 1
② 再点一次 → `_on` 翻 0 → 看 cell.val 是否也变 0
若 cell.val 始终跟随 _on ⇒ 「换取值源」有效，压制关系不影响结果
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
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"
GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

SNAP = r"""(function(){
  var o={};
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    var c=d&&d['touch_drag25'];
    o.cellVal=c?c.val:null; o.cellPrio=c?c.prio:null;
  }catch(e){}
  try{
    var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
    var i=cm.getParameterIndex('touch_drag25');
    o.core=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null;
  }catch(e){}
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
    var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
    o.on=t?t.on:null;
  }catch(e){}
  return JSON.stringify(o);
})()"""

SCREENOF = r"""(function(){
  var s=window.__L2_SCREENOF?window.__L2_SCREENOF('TouchDrag25'):null;
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  return JSON.stringify({at:[s.cx,s.cy], hit:hit});
})()"""


def click(pg):
    g = pg.ev(SCREENOF)
    if isinstance(g, str):
        try:
            g = json.loads(g)
        except Exception:
            g = {}
    if g.get('err') or g.get('hit') != 'TouchDrag25':
        return None
    sx, sy = g['at']
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.08)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    return (sx, sy)


pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='p0prio')
try:
    time.sleep(22)
    pg.ev(CUT)
    time.sleep(14)
    for t in range(5):
        pg.ev(PLAY_IDLE1)
        time.sleep(1.5)
        if pg.ev(GROUP) == 'idle1':
            break

    print('group:', pg.ev(GROUP))
    print('\n=== 三轮 toggle（判据：cellVal 是否跟随 on）===')
    prev = None
    for i in range(4):
        s0 = pg.ev(SNAP)
        at = click(pg)
        time.sleep(1.3)
        s1 = pg.ev(SNAP)
        if isinstance(s0, str):
            try:
                s0 = json.loads(s0)
            except Exception:
                s0 = {}
        if isinstance(s1, str):
            try:
                s1 = json.loads(s1)
            except Exception:
                s1 = {}
        follow = (s1.get('cellVal') == s1.get('on')
                  and s1.get('core') == s1.get('on'))
        print('  轮%d 点(%s): on %s→%s  cellVal %s→%s  core %s→%s  follow=%s'
              % (i + 1, at, s0.get('on'), s1.get('on'),
                 s0.get('cellVal'), s1.get('cellVal'),
                 s0.get('core'), s1.get('core'),
                 '✅' if follow else '❌'))
        if not follow:
            print('       ❌ cellVal/on/core 不一致 => 审核员的压制指控成立')
            break
        prev = s1
    else:
        print('\n✅ 四轮全部跟随 => 「换取值源」有效，P_STATE 压制不影响结果')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass