"""用户报告的核心：符纸播完后连续点判定区8，第四次是否重播。

## 用户原话（2026-12-09）
「游戏里符纸播完后连续点同一处第四次重新播动作8，但是现在没有重播，画面却抖动」

## 已确认的链路（上一轮实测）
```
初始:   TouchDrag6 可点 (818,408)    Param 0/0/0
点6后:  TouchDrag7 可点              Param162=0 163=1 164=0   第1张
点7后:  TouchDrag8 可点              Param162=1 163=1 164=0   第2张
点8后:  TouchDrag8 仍在              Param162=1 163=1 164=1   第3张
```

## 本脚本
点满三张后，继续点 TouchDrag8 四次，每次抽帧看 Param164 是否从 0 重走。
**真重播的判据**：Param164 出现 <1 的中间值（说明动作从第 0 帧重新开始）。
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

# 点区 + 抽帧 40 帧记录 Param164
CLICK_TRACE = r"""(function(name){
  var s=window.__L2_SCREENOF(name);
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  if(hit!==name) return JSON.stringify({err:'HIT', got:hit});
  var w=document.getElementById('l2wrap');
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:s.cx,clientY:s.cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:(t==='pointerdown'?0.5:0)});};
  w.dispatchEvent(mk('pointerdown',1)); w.dispatchEvent(mk('pointerup',0));
  /* 抽帧 */
  window.__ft=[]; var n=0;
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var i4=cm.getParameterIndex('Param164');
  var i3=cm.getParameterIndex('Param163');
  function tick(){
    window.__ft.push([i4>=0?+cm.getParameterValueByIndex(i4).toFixed(3):null,
                      i3>=0?+cm.getParameterValueByIndex(i3).toFixed(3):null]);
    if(++n<40) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  return JSON.stringify({ok:true, at:[s.cx,s.cy], n:s.n});
})(__NAME__)"""

READ_FT = r"""(function(){return JSON.stringify(window.__ft||[]);})()"""

GROUPS = r"""(function(){
  try{
    var mm=window.__l2ModelRef().internalModel.motionManager;
    window.__grpLog=window.__grpLog||[];
    if(!window.__grpHook){
      window.__grpHook=setInterval(function(){
        var g=String((mm.state||{}).currentGroup||'');
        var L=window.__grpLog;
        if(!L.length||L[L.length-1].g!==g){ L.push({t:Math.round(performance.now()),g:g}); }
      },16);
    }
    return 'HOOKED';
  }catch(e){ return 'ERR'; }
})()"""

READ_GRP = r"""(function(){return JSON.stringify((window.__grpLog||[]).slice(-30));})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8replay4')
try:
    time.sleep(20)
    pg.ev(CUT)
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)
    pg.ev("(function(){try{window.__l2play('idle21')}catch(e){};return 1})()")
    time.sleep(4)
    print('group hook:', pg.ev(GROUPS))

    # 点满三张
    print('\n=== 点满三张 ===')
    for z in ('TouchDrag6', 'TouchDrag7', 'TouchDrag8'):
        r = pg.ev(CLICK_TRACE.replace('__NAME__', json.dumps(z)))
        print(f'  {z}: {r}')
        time.sleep(6.5)

    # 三张满了，现在连续点 TouchDrag8 四次
    print('\n=== 三张满后，连续点 TouchDrag8 四次 ===')
    for i in range(1, 5):
        pg.ev('(function(){window.__grpLog=[];return 1})()')
        r = pg.ev(CLICK_TRACE.replace('__NAME__', '"TouchDrag8"'))
        print(f'\n第 {i} 次: {r}')
        time.sleep(1.2)
        ft = pg.ev(READ_FT)
        if isinstance(ft, str):
            try:
                ft = json.loads(ft)
            except Exception:
                ft = []
        # 判据：Param164 是否出现 <1 的中间值 = 从 0 重走 = 真重播
        p4 = [v[0] for v in ft if v and v[0] is not None]
        low = [x for x in p4 if x < 0.99]
        print(f'  Param164 序列(前12): {p4[:12]}')
        print(f'  出现 <1 的中间值: {len(low)} 个  ⇒ {"✅ 真重播" if low else "❌ 没重播"}')
        g = pg.ev(READ_GRP)
        print(f'  group 序列: {g}')
        time.sleep(4.5)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass