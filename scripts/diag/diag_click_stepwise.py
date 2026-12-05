"""逐次点击的完整取证：命中的区 / listener 命中条目 / 参数前后值。

## 要回答
实测第 6 次点击时 touch_drag26 从 5 → 0（回绕），touch_drag27 停在 3。
aw 只 +1（前面每次 +2）⇒ 第 6 次只有一条 listener 命中。

## 可能原因
① 第 6 次点到的区不是 TouchDrag23（几何随参数动了 / 被别的区抢了）
② 命中了某个 TouchIdle2/5/8/12 ⇒ 触发 touch_drag26 的 mode=2 置零
③ touch_drag27 被某个 state_sets 或 curve 压回 3

## 做法
每次点击前记录：命中区名清单；点击后记录：参数值 + aw 增量 + dragTarget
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

# 点击前：命中谁
HIT = r"""
(function(cx,cy){try{
  var f=window.__l2LocalHitAll; if(typeof f!=='function') return 'no exit';
  var r=f(cx,cy);
  return JSON.stringify((r||[]).map(function(o){
    return o? (o.name+'|area='+(o.area!==undefined? (+o.area).toFixed(1):'?')
              +'|idx='+o.idx) : null; }).filter(Boolean));
}catch(e){return 'ERR:'+e}})(%d,%d)
"""

STATE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel; var o={v:{}};
  ['touch_drag23','touch_drag24','touch_drag25','touch_drag26','touch_drag27'].forEach(function(p){
    var i=cm.getParameterIndex(p); o.v[p]= i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2):null;});
  o.aw=window.__l2AccumWrites||0;
  o.tgt=JSON.parse(JSON.stringify(window.__l2DragTarget||{}));
  o.group=(m.internalModel.motionManager.state||{}).currentGroup||null;
  o.pill=((document.getElementById('l2Hit')||{}).textContent||'').slice(0,30);
  // TouchIdle2/5/8/12 这几个置零区的可见性
  o.zeroZones={};
  ['TouchIdle2','TouchIdle5','TouchIdle8','TouchIdle12'].forEach(function(nm){
    var idx=cm.getDrawableIndex(nm);
    if(idx<0){ o.zeroZones[nm]='no'; return; }
    o.zeroZones[nm]=cm.getDrawableDynamicFlagIsVisible?cm.getDrawableDynamicFlagIsVisible(idx):'?';
  });
  return JSON.stringify(o);
}catch(e){return 'ERR:'+e}})()
"""

DISP = r"""(function(cx,cy){try{
  var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },60);
  return 'ok';}catch(e){return 'ERR:'+e}})(%d,%d)"""


def main():
    print('== 逐次点击取证（%s / 点 %s）==' % (SHIP, PT))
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

        prev_aw = 0
        for i in range(8):
            hit = tab.ev(HIT % (PT[0], PT[1]))
            st = tab.ev(STATE)
            d = json.loads(st) if st and st != 'null' else {}
            v = d.get('v') or {}
            aw = d.get('aw') or 0
            print('\n  ── 第 %d 次点击 ──' % (i + 1))
            print('    点击前命中: %s' % hit)
            print('    参数: d23=%s d24=%s d25=%s d26=%s d27=%s'
                  % (v.get('touch_drag23'), v.get('touch_drag24'),
                     v.get('touch_drag25'), v.get('touch_drag26'),
                     v.get('touch_drag27')))
            print('    aw=%s (Δ%s)  group=%s  pill=%s'
                  % (aw, aw - prev_aw, d.get('group'), d.get('pill')))
            print('    dragTarget=%s' % json.dumps(d.get('tgt')))
            print('    置零区可见性: %s' % json.dumps(d.get('zeroZones')))
            prev_aw = aw
            tab.ev(DISP % (PT[0], PT[1]))
            time.sleep(1.0)
    finally:
        tab.close()


if __name__ == '__main__':
    main()
