"""验证：撤回 moc3 钳制后 touch_drag27 能涨过 3（真源允许越界）。

## 真源判据
`fixParameterTargetValue` 只有三层（方向门控 / abs / config range）。
`touch_drag27` 的 config range = [-999, 999]、drag_direct=1、range_abs=1
⇒ 连点 TouchDrag23（+1）应能超过 3，直到 config 上界 999。

## 判据（读载荷）
① 连点 6 次 ⇒ touch_drag27 序列应为 1,2,3,4,5,6（不再钳在 3）
② touch_drag26 仍钳在 5（它的 config range 是 [0,5]，那是真源配置，不是 moc3）
③ `__l2Moc3Clamp` 不再增长（钳制已撤）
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
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % SHIP
FAILS = []

# tab 不是 URL 参数（技能 §41），必须真实点击 mTabs 的 live2d 项
OPEN_L2D = r"""(function(){
  var tl=document.getElementById('mTabs'); if(!tl) return 'NO_TABS';
  for(var i=0;i<tl.children.length;i++){
    var c=tl.children[i];
    if(c.dataset && c.dataset.k==='live2d' && !c.classList.contains('dis')){
      if(c.classList.contains('on')) return 'ALREADY';
      c.click(); return 'CLICKED';
    }
  }
  return 'NO_L2D_TAB';
})()"""


def ok(n, c, d=''):
    print('  [%s] %s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


V = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel; var o={};
  ['touch_drag26','touch_drag27'].forEach(function(p){
    var i=cm.getParameterIndex(p); o[p]= i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2):null;});
  o.clamp=(window.__l2Moc3Clamp||0);
  o.aw=(window.__l2AccumWrites||0);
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
    print('== 撤回 moc3 钳制后的验证（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        # 先等页面加载（window.GALLERY 就绪），否则 mTabs 还是 null
        for _ in range(120):
            if tab.ev("(function(){return typeof window.GALLERY==='object'?1:0})()") == 1:
                break
            time.sleep(0.5)
        # tab 不是 URL 参数：必须真实点击 mTabs 的 live2d 项，否则模型永不加载
        print('  切 live2d tab:', tab.ev(OPEN_L2D))
        time.sleep(2)
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(2.5)
        tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(3.5)

        # 找点
        r = tab.ev(r"""(function(){
          var f=window.__l2LocalHitAll; var w=document.getElementById('l2wrap');
          if(!f||!w) return '{}';
          var rr=w.getBoundingClientRect();
          for(var iy=1;iy<240;iy++){ for(var ix=1;ix<240;ix++){
            var cx=rr.left+rr.width*ix/240, cy=rr.top+rr.height*iy/240;
            var arr=null; try{ arr=f(cx,cy); }catch(e){ continue; }
            if(!arr) continue;
            for(var k=0;k<arr.length;k++){ var o=arr[k];
              if(o&&o.name==='TouchDrag23') return JSON.stringify([Math.round(cx),Math.round(cy)]); }
          }}
          return '{}';})()""")
        d = json.loads(r or '{}')
        pt = d if isinstance(d, list) else None
        if not pt:
            pt = [1022, 402]   # 已知可用点（坐标系 bug 使扫描常漏）
            print('  扫描未命中，用已知点', pt)
        else:
            print('  点击点:', pt)
        print('  起点:', tab.ev(V))

        print('\n  连点 TouchDrag23 6 次：')
        seq = []
        for i in range(6):
            tab.ev(DISP % (pt[0], pt[1]))
            time.sleep(0.9)
            v = json.loads(tab.ev(V) or '{}')
            seq.append(v)
            print('    第 %d 次: d27=%-6s d26=%-5s clamp=%-3s aw=%s'
                  % (i + 1, v.get('touch_drag27'), v.get('touch_drag26'),
                     v.get('clamp'), v.get('aw')))

        d27 = [x.get('touch_drag27') for x in seq]
        d26 = [x.get('touch_drag26') for x in seq]
        clamp = [x.get('clamp') for x in seq]

        ok('touch_drag27 越过 3（真源允许越界）',
           any(x is not None and x > 3 for x in d27), 'd27=%s' % d27)
        ok('touch_drag27 单调递增',
           all(a is not None and b is not None and b >= a for a, b in zip(d27, d27[1:])),
           'd27=%s' % d27)
        ok('touch_drag26 仍钳在 5（config range=[0,5]）',
           d26 and d26[-1] == 5, 'd26=%s' % d26)
        ok('moc3 钳制不再触发',
           all((c or 0) == 0 for c in clamp), 'clamp=%s' % clamp)
    finally:
        tab.close()
    return rep()


def rep():
    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] moc3 钳制已撤回，参数按真源可越界')
    return 0


if __name__ == '__main__':
    sys.exit(main())
