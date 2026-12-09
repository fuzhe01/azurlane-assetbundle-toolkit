"""验证符纸三区「逐层出现」的递进关系 + 判定区8 连续点击重播。

## 已在 idle21 下确认
```
TouchDrag6  bbox=[-2.2,-7.2,3.1,7.3]   sof=[818,408,n=3036]   ← 可点
TouchDrag7  bbox=[-58.2,-526.6,...]    sof=null              ← 画布外
TouchDrag8  bbox=[-24.6,-586.1,...]    sof=null              ← 画布外
```

## 要验证
① 点 TouchDrag6 后，TouchDrag7 是否进入可点区
② 再点 TouchDrag7 后，TouchDrag8 是否进入可点区
③ TouchDrag8 连续点击时，动作是否重播（Param164 从 0 重走 = 真重播）

## 用户报告（2026-12-09）
「符纸播完后连续点同一处第四次重新播动作8，但现在没重播，画面却抖动」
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

STAT = r"""(function(){
  var m=(typeof window.__l2ModelRef==='function')?window.__l2ModelRef():null;
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={g:String(((m.internalModel.motionManager.state)||{}).currentGroup||'')};
  ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(n){
    var s=null; try{ s=window.__L2_SCREENOF(n); }catch(e){}
    o[n]= (s&&s.cx!==undefined)?{cx:s.cx,cy:s.cy,n:s.n}:null;
  });
  ['Param162','Param163','Param164'].forEach(function(p){
    var i=cm.getParameterIndex(p);
    o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;
  });
  return JSON.stringify(o);
})()"""

# 页面内点某个区 + 抽帧记录 Param164
CLICK_TRACE = r"""(function(name){
  var s=window.__L2_SCREENOF(name);
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  if(hit!==name) return JSON.stringify({err:'HIT', got:hit, at:[s.cx,s.cy]});
  var w=document.getElementById('l2wrap');
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:s.cx,clientY:s.cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:(t==='pointerdown'?0.5:0)});};
  w.dispatchEvent(mk('pointerdown',1)); w.dispatchEvent(mk('pointerup',0));
  return JSON.stringify({ok:true, at:[s.cx,s.cy], n:s.n});
})(__NAME__)"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8chain')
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

    print('=== 初始（idle21）===')
    print(' ', pg.ev(STAT))

    # ① 点 TouchDrag6
    print('\n=== ① 点 TouchDrag6 ===')
    r = pg.ev(CLICK_TRACE.replace('__NAME__', '"TouchDrag6"'))
    print(' 结果:', r)
    time.sleep(6)   # 等动作播完
    print(' 点后:', pg.ev(STAT))

    # ② 点 TouchDrag7（若出现）
    print('\n=== ② 点 TouchDrag7 ===')
    r = pg.ev(CLICK_TRACE.replace('__NAME__', '"TouchDrag7"'))
    print(' 结果:', r)
    time.sleep(6)
    print(' 点后:', pg.ev(STAT))

    # ③ 点 TouchDrag8（若出现）
    print('\n=== ③ 点 TouchDrag8 ===')
    r = pg.ev(CLICK_TRACE.replace('__NAME__', '"TouchDrag8"'))
    print(' 结果:', r)
    time.sleep(6)
    print(' 点后:', pg.ev(STAT))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass