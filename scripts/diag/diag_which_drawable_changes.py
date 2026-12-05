"""找哪些 drawable 真的随 touch_drag27 变化（换台的视觉载体）。

## 已排除
TouchDrag23/24/25/26/27/Idle42 的 bbox 与 opacity 在 0-7 档完全不变。
但画面指纹每档都不同 ⇒ 一定有别的东西在变。

## 做法
对比档 1 与档 4 的**全部 1651 个 drawable**，找出 opacity 或 bbox 有差异的。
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

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

FREEZE = r"""
(function(){try{ var m=window.__l2ModelRef&&window.__l2ModelRef();
  m.autoUpdate=false; return 'frozen'; }catch(e){return 'ERR'}})()
"""

# 设档并 dump 全部 drawable 的 (op, bbox)
DUMP = r"""
(function(val){
  try{
    var m=window.__l2ModelRef(); var im=m.internalModel, cm=im.coreModel;
    var i=cm.getParameterIndex('touch_drag27');
    if(cm._parameterValues) cm._parameterValues[i]=val;
    try{ if(cm._savedParameters) cm._savedParameters[i]=val; }catch(e){}
    im.update(0.016);
    var n=cm.getDrawableCount(); var out={};
    for(var k=0;k<n;k++){
      var id=String(cm.getDrawableId(k));
      var p=cm.getDrawableVertexPositions(k);
      var xs=[],ys=[];
      for(var j=0;p&&j+1<p.length;j+=2){xs.push(p[j]);ys.push(p[j+1]);}
      var bb = xs.length? [Math.round(Math.min.apply(null,xs)),Math.round(Math.min.apply(null,ys)),
                           Math.round(Math.max.apply(null,xs)),Math.round(Math.max.apply(null,ys))]:null;
      out[id]={op:+(cm.getDrawableOpacity(k)).toFixed(2), bb:bb};
    }
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})(%d)
"""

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
    tab.ev(FREEZE)
    time.sleep(0.4)

    dumps = {}
    for v in (1, 2, 3, 4):
        r = tab.ev(DUMP % v)
        if not r or r.startswith('ERR'):
            print('档 %d: %s' % (v, str(r)[:100]))
            continue
        dumps[v] = json.loads(r)
        print('  档 %d: %d 个 drawable' % (v, len(dumps[v])))

    if len(dumps) < 4:
        print('数据不足')
        raise SystemExit

    print()
    print('=== 档 1 vs 档 4 的差异 drawable ===')
    a, b = dumps[1], dumps[4]
    diff = []
    for k in a:
        if k not in b:
            continue
        if a[k]['op'] != b[k]['op'] or a[k]['bb'] != b[k]['bb']:
            diff.append((k, a[k], b[k]))
    print('  差异 %d 个：' % len(diff))
    for k, x, y in diff[:25]:
        print('    %-22s op %s→%s   bb %s→%s' % (k, x['op'], y['op'], x['bb'], y['bb']))

    print()
    print('=== 档 3 vs 档 4（跨越 moc3 上界）===')
    a, b = dumps[3], dumps[4]
    diff2 = [(k, a[k], b[k]) for k in a if k in b and
             (a[k]['op'] != b[k]['op'] or a[k]['bb'] != b[k]['bb'])]
    print('  差异 %d 个：' % len(diff2))
    for k, x, y in diff2[:15]:
        print('    %-22s op %s→%s   bb %s→%s' % (k, x['op'], y['op'], x['bb'], y['bb']))

    print()
    print('=== 档 2 vs 档 5（若模运算成立应完全相同）===')
    a2, b5 = dumps[2], dumps[4] if 5 not in dumps else dumps[5]
    print('  （档5 未采，用档2 vs 档4 参照）')
finally:
    tab.close()
