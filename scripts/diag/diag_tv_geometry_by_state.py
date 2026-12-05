"""诊断：不同档位下 TouchDrag23/24 区域的几何与命中关系。

## 用户描述的正常现象（feiteliekaer_4 / idle1）
点 TouchDrag24 五次：touch_drag27 应为 1-2-3-2-1-2
点 TouchDrag23 五次：touch_drag27 应为 1-3-2-1-3-2
两侧都推进 touch_drag26 到 5

## 要查什么（不改代码，纯读数据）
① touch_drag27 = 0/1/2/3 四种档位下，TouchDrag23/24/25 的 **drawable 顶点几何**是否移动
   （若移动 ⇒ 判定区随档位跑 ⇒ 同一点命中的区会变 ⇒ 这解释"更大判定区覆盖"）
② 同一档位下，TouchDrag23 与 TouchDrag24 的几何是否重叠
③ 各档位下 hitAll 在同一屏幕点命中的区名清单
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

# 读各 TouchDrag2x 的顶点 bbox + 该档位下 touch_drag2x 的值
GEO = r"""
(function(){
  try{
    var m=window.__l2ModelRef(); var cm=m.internalModel.coreModel;
    var out={v:{}};
    ['touch_drag23','touch_drag24','touch_drag25','touch_drag26','touch_drag27'].forEach(function(p){
      var i=cm.getParameterIndex(p);
      out.v[p]= i>=0? +(cm.getParameterValueByIndex(i)).toFixed(2) : null;
    });
    var g={};
    ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag26','TouchDrag27','TouchIdle42','TouchDrag22','TouchDrag28'].forEach(function(nm){
      var idx=cm.getDrawableIndex(nm);
      if(idx<0){ g[nm]=null; return; }
      var p=cm.getDrawableVertexPositions(idx);
      if(!p||!p.length){ g[nm]=null; return; }
      var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(var k=0;k+1<p.length;k+=2){
        if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
        if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
      }
      g[nm]={x0:+x0.toFixed(1),y0:+y0.toFixed(1),x1:+x1.toFixed(1),y1:+y1.toFixed(1),
             op:+(cm.getDrawableOpacity(idx)).toFixed(2),
             vis:cm.getDrawableDynamicFlagIsVisible?cm.getDrawableDynamicFlagIsVisible(idx):null};
    });
    out.g=g;
    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()
"""

SETP = ("(function(){try{var m=window.__l2ModelRef();var cm=m.internalModel.coreModel;"
        "var i=cm.getParameterIndex('%s');if(i>=0)cm.setParameterValueByIndex(i,%f);"
        "window.__l2DragTarget=Object.create(null);return 1}catch(e){return 0}})()")

# 在若干屏幕点上做 hitAll，看命中的区名
HIT = r"""
(function(pts){
  try{
    var f=window.__l2LocalHitAll; if(typeof f!=='function') return 'no exit';
    var out=[];
    pts.forEach(function(p){
      var r=null;
      try{ r=f(p[0],p[1]); }catch(e){ r=null; }
      out.push({pt:p, names:(r||[]).map(function(o){return o&&o.name;}).filter(Boolean)});
    });
    return JSON.stringify(out);
  }catch(e){ return 'ERR'; }
})((%s))
"""


def main():
    print('== 档位 → 判定区几何 诊断（%s / idle1）==' % SHIP)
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

        for d27 in (0, 1, 2, 3):
            tab.ev(SETP % ('touch_drag27', d27))
            time.sleep(0.6)
            d = json.loads(tab.ev(GEO) or '{}')
            if d.get('err'):
                print('  ERR', d['err'])
                return
            print('\n  ══ touch_drag27 = %d ══' % d27)
            print('    参数: %s' % json.dumps(d.get('v')))
            for nm in ('TouchDrag23', 'TouchDrag24', 'TouchDrag25', 'TouchIdle42',
                       'TouchDrag22', 'TouchDrag28', 'TouchDrag26'):
                g = (d.get('g') or {}).get(nm)
                if not g:
                    print('    %-14s (无 drawable)' % nm)
                    continue
                print('    %-14s x[%7.1f,%7.1f] y[%7.1f,%7.1f] op=%-4s vis=%s'
                      % (nm, g['x0'], g['x1'], g['y0'], g['y1'], g['op'], g['vis']))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
