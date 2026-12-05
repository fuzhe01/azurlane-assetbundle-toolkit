"""找「1-2-3 循环」的真正载体：哪个参数在视觉上是换台，且能被点到循环。

## 已排除
touch_drag27：moc3 不做模运算（档4 与档1 表现不同），视觉是「画幅平移」不是换台
Lua fixParameterTargetValue：只钳制

## 本轮做法
① 穷举设 touch_drag26 / 27 的组合（0-5 × 0-3），dump 全部 drawable，
   找「每个取值对应一组不同画幅」的参数 —— 那才是换台载体
② 同时读 idle1 的完整曲线，看有没有参数在 1-2-3 之间循环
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

# 设两个参数，dump 电视区所有 ArtMesh 的 bbox（这些才是画幅载体）
DUMP = r"""
(function(a,b){
  try{
    var m=window.__l2ModelRef(); var im=m.internalModel, cm=im.coreModel;
    var ia=cm.getParameterIndex('touch_drag26');
    var ib=cm.getParameterIndex('touch_drag27');
    if(cm._parameterValues){ cm._parameterValues[ia]=a; cm._parameterValues[ib]=b; }
    try{ if(cm._savedParameters){ cm._savedParameters[ia]=a; cm._savedParameters[ib]=b; } }catch(e){}
    im.update(0.016);
    // 只取 bbox 宽的 ArtMesh（电视画幅那批）
    var n=cm.getDrawableCount(); var out={};
    for(var k=0;k<n;k++){
      var id=String(cm.getDrawableId(k));
      if(id.indexOf('ArtMesh')!==0) continue;
      var p=cm.getDrawableVertexPositions(k);
      if(!p||!p.length) continue;
      var xs=[],ys=[];
      for(var j=0;j+1<p.length;j+=2){xs.push(p[j]);ys.push(p[j+1]);}
      var x0=Math.min.apply(null,xs), x1=Math.max.apply(null,xs);
      if(x1-x0 < 200) continue;              /* 只看宽 > 200 的（电视画幅） */
      out[id]=[Math.round(x0),Math.round(x1),Math.round(Math.max.apply(null,ys)-Math.min.apply(null,ys))];
    }
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})(%d,%d)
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

    print('== 组合扫描：touch_drag26 × touch_drag27 ==')
    print('   只看宽 > 200 的 ArtMesh（电视画幅）')
    print()
    sig = {}
    for d26 in range(0, 6):
        for d27 in range(0, 4):
            r = tab.ev(DUMP % (d26, d27))
            if not r or r.startswith('ERR'):
                continue
            d = json.loads(r)
            key = json.dumps(d, sort_keys=True)
            sig[(d26, d27)] = key
            if d27 == 0 or (d26 == 0):
                first = list(d.items())[:2]
                print('  d26=%-2d d27=%-2d  %s  %s'
                      % (d26, d27, len(d), first))

    print()
    print('  === 只看 d27 的影响（固定 d26=0）===')
    base = sig.get((0, 0))
    for d27 in range(0, 4):
        k = sig.get((0, d27))
        print('    d27=%d 与 d27=0 相同? %s' % (d27, k == base))

    print()
    print('  === 只看 d26 的影响（固定 d27=0）===')
    for d26 in range(0, 6):
        k = sig.get((d26, 0))
        print('    d26=%d 与 d26=0 相同? %s' % (d26, k == base))

    print()
    print('  === 是否有 d26 之间的「循环」相等（找模运算证据）===')
    groups = {}
    for d26 in range(0, 6):
        k = sig.get((d26, 0))
        groups.setdefault(k, []).append(d26)
    for k, vs in groups.items():
        if len(vs) > 1:
            print('    d26 取值 %s 画面相同 ← 存在循环/等价' % vs)

    print()
    print('  === 不同取值数 ===')
    print('    d26 有 %d 种不同画面（0-5）'
          % len(set(sig.get((x, 0)) for x in range(6) if (x, 0) in sig)))
    print('    d27 有 %d 种不同画面（0-3）'
          % len(set(sig.get((0, x)) for x in range(4) if (0, x) in sig)))
finally:
    tab.close()
