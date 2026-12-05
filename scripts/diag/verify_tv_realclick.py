"""用屏幕坐标扫 TouchDrag23/24 的真实点击点，然后真实点击。

## 上一轮失败原因
`localHitAll(cx, cy)`（L16342）内部：
```js
const r = wrap.getBoundingClientRect();
const lp = mdl.toLocal(new PIXI.Point(cx - r.left, cy - r.top));
```
⇒ 入参是**屏幕/client 坐标**，不是 canvas 像素。我传 canvas 像素 ⇒ 全部 `[]`。
"""
import json
import sys
import time

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cdp_tab import Tab

SHIP = 'feiteliekaer_4'
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP
FAILS = []


def ok(n, c, d=''):
    print('  [%s] %s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


SCAN = r"""
(function(){
  try{
    var f=window.__l2LocalHitAll;
    if(typeof f!=='function') return 'no fn';
    var w=document.getElementById('l2wrap');
    if(!w) return 'no wrap';
    var r=w.getBoundingClientRect();
    var hits={};
    var NX=40, NY=40;
    for(var iy=1; iy<NY; iy++){
      for(var ix=1; ix<NX; ix++){
        var cx=r.left+r.width*ix/NX;
        var cy=r.top+r.height*iy/NY;
        var arr=null;
        try{ arr=f(cx,cy); }catch(e){ continue; }
        if(!arr||!arr.length) continue;
        for(var k=0;k<arr.length;k++){
          var o=arr[k]; var n=o&&o.name; if(!n) continue;
          if(!hits[n]) hits[n]=[];
          if(hits[n].length<2) hits[n].push([Math.round(cx),Math.round(cy)]);
        }
      }
    }
    return JSON.stringify({rect:{l:Math.round(r.left),t:Math.round(r.top),
      w:Math.round(r.width),h:Math.round(r.height)}, n:Object.keys(hits).length, hits:hits});
  }catch(e){ return 'ERR:'+e; }
})()
"""

VALUES = r"""
(function(){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
    var cm=m.internalModel.coreModel;
    var out={};
    ['touch_drag23','touch_drag24','touch_drag26','touch_drag27'].forEach(function(p){
      var i=cm.getParameterIndex(p);
      out[p]= i>=0? +cm.getParameterValueByIndex(i) : null;
    });
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})()
"""

CLICK = r"""
(function(cx,cy){try{
  var w=document.getElementById('l2wrap');
  var cv=null; var cs=document.querySelectorAll('canvas');
  for(var i=0;i<cs.length;i++){ if(cs[i].parentElement&&cs[i].parentElement.id==='l2wrap'){cv=cs[i];break;} }
  if(!cv) return 'no canvas';
  function fire(t,b){var e=new PointerEvent(t,{clientX:cx,clientY:cy,
    bubbles:true,cancelable:true,pointerId:1,pointerType:'mouse',
    isPrimary:true,button:0,buttons:b});
    (t==='pointerdown'?cv:document).dispatchEvent(e);}
  fire('pointerdown',1);
  setTimeout(function(){ fire('pointerup',0); }, 80);
  return 'ok';
}catch(e){return 'ERR:'+e}})(%d,%d)
"""


def main():
    print('== 真实点击验证（%s）==' % SHIP)
    tab = Tab(URL)
    try:
        for _ in range(90):
            a = tab.ev('typeof window.__l2LocalHitAll')
            b = tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                       "return m?1:0})()")
            if a == 'function' and b == 1:
                break
            time.sleep(0.5)
        time.sleep(1.5)
        print('  初始:', tab.ev(VALUES))

        scan = tab.ev(SCAN)
        if str(scan).startswith('no ') or str(scan).startswith('ERR'):
            ok('扫描出口可用', False, str(scan)[:100])
            return r()
        s = json.loads(scan)
        print('  wrap 矩形:', s.get('rect'))
        print('  扫到 %d 个区' % s['n'])
        hits = s['hits']
        for nm in ('TouchDrag23', 'TouchDrag24', 'TouchDrag27'):
            print('    %-14s %s' % (nm, hits.get(nm, '(未命中)')))

        if 'TouchDrag23' not in hits:
            ok('TouchDrag23 可被点的到', False, '扫描未命中')
            return r()

        cx, cy = hits['TouchDrag23'][0]
        print('\n  用 (%d, %d) 真实点击 5 次：' % (cx, cy))
        seq = []
        for i in range(5):
            tab.ev(CLICK % (cx, cy))
            time.sleep(0.8)
            v = json.loads(tab.ev(VALUES) or '{}')
            seq.append(v)
            print('    第 %d 次: %s' % (i + 1, v))

        d23 = [x.get('touch_drag23') for x in seq]
        d26 = [x.get('touch_drag26') for x in seq]
        d27 = [x.get('touch_drag27') for x in seq]
        ok('真实点击驱动 touch_drag23', len(set(d23)) > 1, 'seq=%s' % d23)
        ok('真实点击驱动 touch_drag27 换台', len(set(d27)) > 1, 'seq=%s' % d27)
        ok('真实点击驱动 touch_drag26 计数', len(set(d26)) > 1, 'seq=%s' % d26)
    finally:
        tab.close()
    return r()


def r():
    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] 真实点击验证通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
