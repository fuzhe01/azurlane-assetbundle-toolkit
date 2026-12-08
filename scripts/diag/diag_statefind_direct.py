"""直接验证 stateFind('TouchDrag25') 是否命中。

## 关键矛盾
实测调用链：actionFor('TouchDrag25') 被调用，zoneStateFor 未被调用
⇒ `const _st0 = stateFind(name)` 返回 falsy ⇒ 走了 clickArmed 分支

但 __stateTogglesInfo() 显示 STOGS 里有 {trigger:"touchdrag25", id:"touch_drag25"}

## 可能原因
① normHit('TouchDrag25') ≠ 'touchdrag25'
② STOGS 与 __stateTogglesInfo 暴露的不是同一个数组
③ stateFind 在 L18178 时 STOGS 已被清空/重建
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

DIAG = r"""(function(){
  var o={};
  /* ① normHit 实测 */
  try{
    var nh=(window.L2DUtil&&window.L2DUtil.normHit);
    o.normHitFn=typeof nh;
    if(typeof nh==='function'){
      o.norm_TouchDrag25=nh('TouchDrag25');
      o.norm_touch_drag25=nh('touch_drag25');
      o.norm_touchdrag25=nh('touchdrag25');
    }
  }catch(e){ o.e1=String(e).slice(0,80); }
  /* ② STOGS 实际内容（经 __stateTogglesInfo） */
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():null;
    o.stCount=info?info.length:0;
    if(info){
      var hit=info.filter(function(t){ return /25/.test(t.id||'') || /25/.test(t.trigger||''); });
      o.st25=hit.map(function(t){ return {id:t.id, trig:t.trigger}; });
      o.triggers25=info.map(function(t){return t.trigger;}).filter(function(t){return /25/.test(t);});
    }
  }catch(e){ o.e2=String(e).slice(0,80); }
  /* ③ 现在能不能拿到 stateFind */
  o.exports=Object.keys(window).filter(function(k){return /stateFind|StateFind/i.test(k);});
  /* ④ 用 __l2ZoneStateFor 反推（它内部可能用了 stateFind） */
  try{
    var z=window.__l2ZoneStateFor;
    if(typeof z==='function'){
      o.zz25=JSON.stringify(z('TouchDrag25'));
      o.zz23=JSON.stringify(z('TouchDrag23'));
    }
  }catch(e){ o.e3=String(e).slice(0,80); }
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='sfverify')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass