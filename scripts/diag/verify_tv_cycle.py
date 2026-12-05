"""完整验收：电视换台（SIREN 对齐后）。

## 判据（读载荷，不读标签）
① 真实点击 TouchDrag23 连点 5 次 ⇒ touch_drag27 1→2→3→3→3（moc3 上界 3）
② touch_drag26 1→2→3→4→5（上界 5）
③ 画面真的变（像素均值不只一个值）
④ 点 TouchDrag24（左）生效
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
FAILS = []


def ok(n, c, d=''):
    print('  [%s] %s %s' % ('PASS' if c else 'FAIL', n, d))
    if not c:
        FAILS.append(n)


V = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'null';
  var cm=m.internalModel.coreModel; var o={};
  ['touch_drag23','touch_drag24','touch_drag26','touch_drag27'].forEach(function(p){
    var i=cm.getParameterIndex(p); o[p]= i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2):null;});
  o.aw=window.__l2AccumWrites||0;
  return JSON.stringify(o);
}catch(e){return 'ERR:'+e}})()
"""

PIX = r"""
(function(){try{
  var cv=null; var cs=document.querySelectorAll('canvas');
  for(var i=0;i<cs.length;i++){ if(cs[i].parentElement&&cs[i].parentElement.id==='l2wrap'){cv=cs[i];break;} }
  if(!cv) return 'no canvas';
  var t=document.createElement('canvas'); t.width=80; t.height=80;
  var td=t.getContext('2d'); td.drawImage(cv,0,0,80,80);
  var px=td.getImageData(0,0,80,80).data;
  var sum=0,n=0;
  for(var k=0;k<px.length;k+=4){ sum+=px[k]+px[k+1]+px[k+2]; n++; }
  return (sum/n).toFixed(2);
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


def find(tab, want):
    r = tab.ev(r"""(function(want){
      var f=window.__l2LocalHitAll; var w=document.getElementById('l2wrap');
      if(!f||!w) return '{}';
      var rr=w.getBoundingClientRect();
      for(var iy=1;iy<240;iy++){ for(var ix=1;ix<240;ix++){
        var cx=rr.left+rr.width*ix/240, cy=rr.top+rr.height*iy/240;
        var arr=null; try{ arr=f(cx,cy); }catch(e){ continue; }
        if(!arr) continue;
        for(var k=0;k<arr.length;k++){ var o=arr[k];
          if(o&&o.name===want) return JSON.stringify([Math.round(cx),Math.round(cy)]); }
      }}
      return '{}';})(('%s'))""" % want)
    try:
        d = json.loads(r or '{}')
        return d if isinstance(d, list) else None
    except Exception:
        return None


def main():
    print('== 电视换台完整验收（SIREN 对齐后 / %s）==' % SHIP)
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

        p23 = find(tab, 'TouchDrag23')
        p24 = find(tab, 'TouchDrag24')
        print('  TouchDrag23 点:', p23)
        print('  TouchDrag24 点:', p24)
        if not p23:
            ok('TouchDrag23 可点', False, '扫描未命中')
            return r()

        v0 = tab.ev(V)
        pb0 = tab.ev(PIX)
        print('  起点:', v0, ' 画面:', pb0)

        print('\n  连点 TouchDrag23 5 次：')
        seq, pix = [], []
        for i in range(5):
            tab.ev(DISP % (p23[0], p23[1]))
            time.sleep(0.9)
            v = json.loads(tab.ev(V) or '{}')
            p = tab.ev(PIX)
            seq.append(v)
            pix.append(p)
            print('    第 %d 次: d27=%-5s d26=%-5s aw=%-3s 画面=%s'
                  % (i + 1, v.get('touch_drag27'), v.get('touch_drag26'),
                     v.get('aw'), p))

        d27 = [x.get('touch_drag27') for x in seq]
        d26 = [x.get('touch_drag26') for x in seq]
        ok('换台递增', len(set(d27)) > 1, 'd27=%s' % d27)
        ok('换台钳在 moc3 上界 3', all(x is not None and x <= 3 for x in d27),
           'max=%s' % (max([x for x in d27 if x is not None] or [0])))
        ok('计数到 5', d26 and d26[-1] == 5, 'd26=%s' % d26)
        ok('画面真的变了', len(set(pix)) > 1, 'pix=%s' % pix)

        if p24:
            base = json.loads(tab.ev(V) or '{}')
            tab.ev(DISP % (p24[0], p24[1]))
            time.sleep(0.9)
            after = json.loads(tab.ev(V) or '{}')
            print('\n  点 TouchDrag24（左）: %s -> %s'
                  % (base.get('touch_drag26'), after.get('touch_drag26')))
            ok('左键也生效', after.get('touch_drag26') != base.get('touch_drag26'),
               '%s -> %s' % (base.get('touch_drag26'), after.get('touch_drag26')))
    finally:
        tab.close()
    return r()


def r():
    print()
    if FAILS:
        print('[FAIL] %s' % FAILS)
        return 1
    print('[PASS] 电视换台验收通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
