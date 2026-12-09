"""实测判定区8（TouchDrag8）多次点击：是否第四次重播。

## 用户报告（2026-12-09）
「游戏里符纸播完后连续点同一处第四次重新播动作8，但是现在没有重播，画面却抖动。
 多次点击判定区8时画面会抖动」

## 真源数据（feiteliekaer_4 / id=40314308）
```
action_trigger = {action:"touch_drag8", down:1, focus:1, type:2}
limit_time = 0.1     ★ 冷却只有 0.1 秒（其它区缺省 4 秒）
revert     = -1      不回弹
ignore_action = 0    动作播放中也响应
```

## 判据（DoD 6.5：读载荷不读状态标签）
每次点击后采样 `motionManager.state.currentGroup` 序列 + `_playingNow()`，
看第 4 次点击时 group 是否**重新进入** touch_drag8。

## 关键前置
必须先把符纸三张点满（touch_drag6/7/8 → Param162/163/164 都=1），
因为用户说的是「符纸播完后」的场景。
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
         'var ns=["TouchDrag23","TouchDrag25","TouchDrag6","TouchDrag8","TouchHead"];'
         'for(var i=0;i<ns.length;i++){try{var s=f(ns[i]);if(s&&s.cx!==undefined)return true;}'
         'catch(e){}}return false;})()')

# 页面内：点 TouchDrag8 + 高频记录 group
CLICK8 = r"""(function(){
  var f=window.__L2_SCREENOF;
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var s=f('TouchDrag8');
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  if(hit!=='TouchDrag8') return JSON.stringify({err:'HIT', got:hit});
  var w=document.getElementById('l2wrap');
  /* 开始逐帧记录 group */
  window.__g8 = window.__g8 || [];
  window.__g8rec = true;
  if(!window.__g8hook){
    window.__g8hook = setInterval(function(){
      if(!window.__g8rec) return;
      try{
        var mm=window.__l2ModelRef().internalModel.motionManager;
        var g=String((mm.state||{}).currentGroup||'');
        var last=window.__g8[window.__g8.length-1];
        if(!last || last.g!==g){
          window.__g8.push({t:Math.round(performance.now()), g:g});
        }
      }catch(e){}
    }, 16);
  }
  var pn = (function(){ try{ return window.__l2PlayingNow?!!window.__l2PlayingNow():null; }catch(e){ return null; } })();
  /* 页面内合成点击 */
  var mk=function(t,b){ return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:s.cx, clientY:s.cy, pointerId:1, pointerType:'mouse', isPrimary:true,
    button:0, buttons:b, width:1, height:1, pressure:(t==='pointerdown'?0.5:0)}); };
  w.dispatchEvent(mk('pointerdown',1));
  w.dispatchEvent(mk('pointerup',0));
  return JSON.stringify({ok:true, at:[s.cx,s.cy], n:s.n, playingBefore:pn});
})()"""

READ_G = r"""(function(){return JSON.stringify({g:(window.__g8||[]).slice(-40)});})()"""

VAL = ('(function(){var m=window.__l2ModelRef(),cm=m.internalModel.coreModel;var o={};'
       '["Param162","Param163","Param164","touch_drag8"].forEach(function(p){'
       'var i=cm.getParameterIndex(p);o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;});'
       'var mm=m.internalModel.motionManager;'
       'o.group=String((mm.state||{}).currentGroup||"");'
       'o.dur=(function(){try{var d=mm.definitions;'
       'for(var k in d){if(k===o.group&&d[k]&&d[k][0])return d[k][0].duration;}return null}catch(e){return null}})();'
       'return JSON.stringify(o);})()')

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8multi')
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

    print('=== 初始状态 ===')
    print(pg.ev(VAL))

    # ① 先点满符纸三张（TouchDrag6/7/8）
    for z in ('TouchDrag6', 'TouchDrag7'):
        r = pg.ev(r"""(function(){
          var s=window.__L2_SCREENOF('%s');
          if(!s||s.cx===undefined) return 'NO_GEOM';
          var w=document.getElementById('l2wrap');
          var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
            clientX:s.cx,clientY:s.cy,pointerId:1,pointerType:'mouse',isPrimary:true,
            button:0,buttons:b,width:1,height:1,pressure:(t==='pointerdown'?0.5:0)});};
          w.dispatchEvent(mk('pointerdown',1)); w.dispatchEvent(mk('pointerup',0));
          return JSON.stringify({at:[s.cx,s.cy]});
        })()""" % z)
        print(f'  点 {z}: {r}')
        time.sleep(1.2)
    print('三张符纸后:', pg.ev(VAL))

    # ② 连续点 TouchDrag8 五次，每次记录 group 序列
    print('\n=== 连续点 TouchDrag8 x5 ===')
    for i in range(1, 6):
        pg.ev('(function(){window.__g8=[];return 1})()')
        r = pg.ev(CLICK8)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        print(f'\n第 {i} 次点击: {json.dumps(r, ensure_ascii=False)}')
        if r.get('err'):
            break
        # 采样 2.2 秒的 group 序列
        time.sleep(2.2)
        g = pg.ev(READ_G)
        v = pg.ev(VAL)
        print(f'  group 序列: {g}')
        print(f'  参数: {v}')
        # 等动作播完（touch_drag8 duration 约 4.8s）
        time.sleep(3.0)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass