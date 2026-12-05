"""决定性验证：touch_drag27 = 0..11 时，电视画面是否有循环（哪两档相同）。

## 前两次测量矛盾（必须先清理）
diag_find_channel_param.py（同时设 d26=0）：
  d27=0 [-156,172] → d27=1 [-171,157] → d27=2 [-186,143] → d27=3 [-202,127]   左移
diag_which_drawable_changes.py（只设 d27）：
  d27=3 [-210,118] → d27=4 [-176,152]                                          右移
⇒ 基线不同（d26 的曲线值没固定）导致两次数值不可比。

## 本版做法（消除所有干扰）
① autoUpdate=false 冻结
② 记录全部 478 个参数的当前值作为基线
③ 只改 touch_drag27，每次改完把**其它参数全部恢复成基线**（只留 d27=目标值）
④ 强制 im.update 一步
⑤ 裁剪电视区（用 ArtMesh 的 bbox 定位），记录像素指纹
⑥ 比较 0..11 各档，输出「哪些档画面相同」

## 判据
若 3 == 6 == 9 且 4 == 7 == 10 ⇒ 周期 3，画面模运算在 moc3/渲染层
若 0..11 全部不同 ⇒ 连续平移，无循环
"""
import base64
import hashlib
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
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'no model';
  m.autoUpdate=false;
  var cm=m.internalModel.coreModel;
  var n=cm.getParameterCount();
  window.__abBase={};
  for(var i=0;i<n;i++){ window.__abBase[i]=cm.getParameterValueByIndex(i); }
  window.__abBaseN=n;
  window.__abP27=cm.getParameterIndex('touch_drag27');
  return JSON.stringify({n:n, i27:window.__abP27});
}catch(e){return 'ERR:'+e}})()
"""

# 恢复全部参数到基线，只把 d27 设成目标值，强制一帧
SET = r"""
(function(val){
  try{
    var m=window.__l2ModelRef(); var im=m.internalModel, cm=im.coreModel;
    var arr=cm._parameterValues, base=window.__abBase, p27=window.__abP27;
    if(!arr||!base) return 'no base';
    for(var k in base){ arr[+k]=base[+k]; }
    arr[p27]=val;                       /* 只留 d27 = 目标值 */
    try{ if(cm._savedParameters){ for(var k2 in base) cm._savedParameters[+k2]=base[+k2];
                                  cm._savedParameters[p27]=val; } }catch(e){}
    im.update(0.001);                   /* 极小 dt，尽量减少动画推进 */
    /* 电视画幅的 bbox（ArtMesh 里最宽的那个） */
    var n=cm.getDrawableCount(), best=null;
    for(var i=0;i<n;i++){
      var id=String(cm.getDrawableId(i));
      if(id!=='ArtMesh'&&id!=='ArtMesh2') continue;
      var p=cm.getDrawableVertexPositions(i); if(!p||!p.length) continue;
      var xs=[],ys=[];
      for(var j=0;j+1<p.length;j+=2){xs.push(p[j]);ys.push(p[j+1]);}
      var w=Math.max.apply(null,xs)-Math.min.apply(null,xs);
      if(!best||w>best.w) best={id:id,w:+w.toFixed(1),
        x0:+Math.min.apply(null,xs).toFixed(1),x1:+Math.max.apply(null,xs).toFixed(1),
        y0:+Math.min.apply(null,ys).toFixed(1),y1:+Math.max.apply(null,ys).toFixed(1)};
    }
    return JSON.stringify(best);
  }catch(e){ return 'ERR:'+e; }
})(%d)
"""


def main():
    print('== touch_drag27 = 0..11 的画面循环验证 ==')
    tab = Tab(URL)
    try:
        for _ in range(90):
            if tab.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "return m?1:0})()") == 1:
                break
            time.sleep(0.5)
        time.sleep(3)
        tab.ev("(function(){try{window.__l2play('idle1');return 1}catch(e){return 0}})()")
        time.sleep(3.5)
        print('  冻结:', tab.ev(FREEZE))
        time.sleep(0.4)

        rows = []
        for v in range(12):
            r = tab.ev(SET % v)
            if not r or r.startswith('no ') or r.startswith('ERR'):
                print('  d27=%-2d %s' % (v, str(r)[:80]))
                continue
            bb = json.loads(r)
            try:
                shot = tab.cmd('Page.captureScreenshot', {'format': 'png'})
                raw = base64.b64decode(shot['data'])
                h = hashlib.sha256(raw).hexdigest()[:10]
            except Exception:
                h = 'ERR'
            rows.append((v, bb, h))
            print('  d27=%-2d  ArtMesh x[%7.1f,%7.1f] 宽%6.1f  画面指纹=%s'
                  % (v, bb['x0'], bb['x1'], bb['w'], h))

        print()
        print('  === 画面指纹分组（同组的档位画面相同）===')
        groups = {}
        for v, bb, h in rows:
            groups.setdefault(h, []).append(v)
        for h, vs in sorted(groups.items(), key=lambda x: x[1][0]):
            mark = '  ← 有重复' if len(vs) > 1 else ''
            print('    %s : %s%s' % (h, vs, mark))

        print()
        print('  === x0 序列（看是否单调 / 是否周期性回到起点）===')
        xs = [(v, bb['x0']) for v, bb, _ in rows]
        print('   ', ', '.join('%d:%s' % (v, x) for v, x in xs))
        same_as_zero = [v for v, x in xs if abs(x - xs[0][1]) < 0.5 and v != 0]
        print('    与 d27=0 等宽的档位:', same_as_zero if same_as_zero else '(无)')
    finally:
        tab.close()


if __name__ == '__main__':
    main()
