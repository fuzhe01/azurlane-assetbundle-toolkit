"""判定区8 重播：用「动作内部时间」作判据。

## pixi-live2d-display 0.4.0 的实际结构（需确认）
```js
model.internalModel.motionManager.state = {
  currentGroup, currentIndex, currentPriority, currentStartTime,
  reserveGroup, reserveIndex, isFinished
}
model.internalModel.motionManager._motions = [...]   // 运行中实例
```

## 判据（三种，任一成立即「真重播」）
① `state.currentStartTime` 变大
② `state.isFinished` 从 true 回到 false
③ 用户可感知的：动作内部帧时间归零

## 兜底判据（最可靠）：抽帧看参数是否「重新走一遍」
`touch_drag8` 的曲线末值是 Param162/163/164 全 =1
若从 0 重新走，采样会先看到它们 <1 再涨到 1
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

# 先看 state 的全部键
KEYS = r"""(function(){
  try{
    var mm=window.__l2ModelRef().internalModel.motionManager;
    var out={state:{}, mm:{}};
    var st=mm.state||{};
    for(var k in st){ out.state[k]= (typeof st[k]==='object')? String(st[k]) : st[k]; }
    for(var k2 in mm){ if(k2.charAt(0)!=='_' && typeof mm[k2]!=='function') out.mm[k2]=String(mm[k2]).slice(0,60); }
    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({err:String(e).slice(0,80)}); }
})()"""

# 抽帧：点 play 后连续 30 帧记录三个符纸参数
PLAY_AND_TRACE = r"""(function(){
  window.__tr8=[];
  try{
    window.__l2play('touch_drag8');
  }catch(e){ return JSON.stringify({err:String(e).slice(0,60)}); }
  var n=0;
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var ix=[cm.getParameterIndex('Param162'),cm.getParameterIndex('Param163'),
          cm.getParameterIndex('Param164')];
  function tick(){
    var a=[];
    for(var j=0;j<3;j++){ a.push(ix[j]>=0?+cm.getParameterValueByIndex(ix[j]).toFixed(3):null); }
    window.__tr8.push(a);
    if(++n<40) requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  return JSON.stringify({started:true});
})()"""

READ_TR = r"""(function(){return JSON.stringify(window.__tr8||[]);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8frm')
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

    print('=== state 全部键 ===')
    print(pg.ev(KEYS))

    # 先把符纸点满（播一次 touch_drag8 到末态）
    print('\n=== 先播一次到末态 ===')
    pg.ev("(function(){try{window.__l2play('touch_drag8')}catch(e){};return 1})()")
    time.sleep(6)
    print(' 末态:', pg.ev('(function(){var cm=window.__l2ModelRef().internalModel.coreModel;var o={};["Param162","Param163","Param164"].forEach(function(p){var i=cm.getParameterIndex(p);o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;});return JSON.stringify(o);})()'))

    # 再播一次，抽帧看是否从 0 重走
    print('\n=== 第二次播 + 抽帧 40 帧 ===')
    print(' 启动:', pg.ev(PLAY_AND_TRACE))
    time.sleep(1.5)
    tr = pg.ev(READ_TR)
    if isinstance(tr, str):
        try:
            tr = json.loads(tr)
        except Exception:
            tr = []
    print(' 帧序列（每帧 [Param162,163,164]）:')
    for i, v in enumerate(tr[:30]):
        print(f'   f{i:02d}: {v}')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass