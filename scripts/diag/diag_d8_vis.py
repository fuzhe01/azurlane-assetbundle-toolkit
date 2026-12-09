"""查 TouchDrag6/7/8 的 drawable 在所有组下的可见性（不是 SCREENOF）。

## 为什么之前 SCREENOF 全 NULL
`__L2_SCREENOF` 内部要求「可点像素足够多」。这三区的 drawable 可能：
  · vis=false（moc3 里被隐藏）
  · 或顶点在画布外
两种都会让 SCREENOF 返回 null，但含义完全不同。

## 本脚本
直接读 drawable 的 vis/opacity/bbox，定位它们为什么不可点。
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
    var di=-1; try{ di=cm.getDrawableIndex(n); }catch(e){}
    if(di<0){ o[n]={err:'NO_DRAWABLE'}; return; }
    var r={};
    try{ r.vis=!!cm.getDrawableDynamicFlagIsVisible(di); }catch(e){}
    try{ r.op=+cm.getDrawableOpacity(di).toFixed(3); }catch(e){}
    try{
      var vs=cm.getDrawableVertexPositions(di);
      if(vs&&vs.length>=8){
        var xs=[],ys=[];
        for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
        r.bbox=[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
                +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
      }else{ r.vertN=vs?vs.length:0; }
    }catch(e){ r.bboxErr=String(e).slice(0,40); }
    o[n]=r;
  });
  return JSON.stringify(o);
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d8vis')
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

    print('=== idle1 下三区的 drawable 状态 ===')
    print(' ', pg.ev(GEO))

    print('\n=== 播 touch_drag6 后（第1张符纸）===')
    pg.ev("(function(){try{window.__l2play('touch_drag6')}catch(e){};return 1})()")
    time.sleep(6)
    print(' ', pg.ev(GEO))

    print('\n=== 再播 touch_drag8（第3张）===')
    pg.ev("(function(){try{window.__l2play('touch_drag8')}catch(e){};return 1})()")
    time.sleep(6)
    print(' ', pg.ev(GEO))
    print('\n参数:', pg.ev('(function(){var cm=window.__l2ModelRef().internalModel.coreModel;var o={};["Param162","Param163","Param164"].forEach(function(p){var i=cm.getParameterIndex(p);o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;});return JSON.stringify(o);})()'))
    print('SCREENOF d8:', pg.ev('(function(){var s=window.__L2_SCREENOF("TouchDrag8");return s?JSON.stringify({cx:s.cx,cy:s.cy,n:s.n,box:s.box}):"NULL";})()'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass