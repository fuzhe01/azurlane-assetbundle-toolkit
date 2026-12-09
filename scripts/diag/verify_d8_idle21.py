"""验证符纸区（TouchDrag6/7/8）在 idle21 下是否可见 + 连续点击是否重播。

## 依据
之前的验证脚本 `verify_talisman_3clicks.py` 里先执行了 `__l2play('idle21')`。
⇒ 符纸区在 idle21 下出现（不是 idle1）。

## 用户最新报告（2026-12-09）
「游戏里符纸播完后连续点同一处第四次重新播动作8，但是现在没有重播，画面却抖动」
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

GEO = r"""(function(){
  var m=(typeof window.__l2ModelRef==='function')?window.__l2ModelRef():null;
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={group:String(((m.internalModel.motionManager.state)||{}).currentGroup||'')};
  ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(n){
    var di=cm.getDrawableIndex(n);
    var r={};
    if(di>=0){
      r.vis=!!cm.getDrawableDynamicFlagIsVisible(di);
      var vs=cm.getDrawableVertexPositions(di);
      if(vs&&vs.length>=8){
        var xs=[],ys=[];
        for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
        r.bbox=[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
                +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
      }
    }else{ r.err='NO_DRAW'; }
    /* 同时看 SCREENOF */
    try{ var s=window.__L2_SCREENOF(n);
      r.sof = (s&&s.cx!==undefined)?[s.cx,s.cy,s.n]:null; }catch(e){ r.sof=null; }
    o[n]=r;
  });
  ['Param162','Param163','Param164'].forEach(function(p){
    var i=cm.getParameterIndex(p);
    o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;
  });
  return JSON.stringify(o);
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8idle21')
try:
    time.sleep(20)
    pg.ev(CUT)
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)

    print('=== 播 idle21（之前验证脚本用的组）===')
    pg.ev("(function(){try{window.__l2play('idle21')}catch(e){};return 1})()")
    time.sleep(4)
    print(' ', pg.ev(GEO))

    if True:
        print('\n=== 若 idle21 仍无几何，试 idle 组直接进 ===')
        pg.ev("(function(){try{window.__l2play('idle')}catch(e){};return 1})()")
        time.sleep(4)
        print(' ', pg.ev(GEO))

        print('\n=== 试 touch_idle8（之前记录里提到过）===')
        pg.ev("(function(){try{window.__l2play('touch_idle8')}catch(e){};return 1})()")
        time.sleep(4)
        print(' ', pg.ev(GEO))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass