"""验证 moc3 关键形态求值是否对越界值做模运算。

## 假设（§12「内核关键形态求值对越界值有独立落点」）
把 touch_drag27 直写成 1/2/3/4/5/6，看 drawable 形态：
  若 4 的形态 == 1、5 == 2、6 == 3  ⇒ moc3 内部做模运算 ⇒ 前端不必实现回绕
  若 4/5/6 都 == 3（钳在最后一档）  ⇒ moc3 只钳不取模 ⇒ 回绕在别处（C# 层）

## 判据（读载荷，不读标签）
对每个档位：
  ① 电视相关 drawable 的 opacity + 顶点 bbox（真实形态量）
  ② 全模型参数向量的 sha 指纹（排除其它参数干扰：每档先把所有参数存底再只改这一个）
  ③ 画面像素指纹（CDP 截图）

⚠️ 必须在改档后**强制跑一帧**（internalModel.update）才会重算形态。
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

SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&tab=live2d' % SHIP

# 冻结到 idle1 的某一帧，避免动画干扰
FREEZE = r"""
(function(){try{
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'no model';
  // 停掉自动更新，改为手动步进
  m.autoUpdate=false;
  return 'frozen';
}catch(e){return 'ERR:'+e}})()
"""

# 设档 + 强制一步 update + 读形态
SET = r"""
(function(val){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 'no model';
    var im=m.internalModel, cm=im.coreModel;
    var i=cm.getParameterIndex('touch_drag27');
    if(i<0) return 'no param';

    // ① 直写参数（绕过 setter 钳制）
    if(cm._parameterValues) cm._parameterValues[i]=val;
    // ② 同步快照，避免 loadParameters 抹回
    try{ if(cm._savedParameters && i<cm._savedParameters.length) cm._savedParameters[i]=val; }catch(e){}

    // ③ 强制一步：update 会重算 drawable 形态
    try{ im.update(0.016); }catch(e){ return 'upd-ERR:'+e; }

    // ④ 读形态
    var out={val:val, arrRead:+Number(cm._parameterValues[i]).toFixed(2)};
    var g={};
    ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag26','TouchDrag27','TouchIdle42'].forEach(function(nm){
      var idx=cm.getDrawableIndex(nm);
      if(idx<0){ g[nm]=null; return; }
      var p=cm.getDrawableVertexPositions(idx);
      var xs=[],ys=[];
      for(var k=0;p&&k+1<p.length;k+=2){xs.push(p[k]);ys.push(p[k+1]);}
      g[nm]={
        op:+(cm.getDrawableOpacity(idx)).toFixed(3),
        vis:cm.getDrawableDynamicFlagIsVisible?cm.getDrawableDynamicFlagIsVisible(idx):null,
        bb: xs.length? [+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
                       +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)] : null
      };
    });
    out.g=g;

    // ⑤ 全参数向量的 sha 指纹（取 3 位小数，忽略浮点末位噪声）
    try{
      var n=cm.getParameterCount(); var parts=[];
      for(var k2=0;k2<n;k2++){ parts.push((+cm.getParameterValueByIndex(k2)).toFixed(3)); }
      var s=parts.join(',');
      var h=0;
      for(var k3=0;k3<s.length;k3++){ h=(h*31 + s.charCodeAt(k3))|0; }
      out.pvec=String(h>>>0);
    }catch(e){ out.pvec='ERR'; }
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})(%d)
"""


def main():
    print('== moc3 越界形态验证（%s）==' % SHIP)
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
        print('  冻结:', tab.ev(FREEZE))
        time.sleep(0.5)

        rows = []
        for v in (0, 1, 2, 3, 4, 5, 6, 7):
            r = tab.ev(SET % v)
            if not r or r.startswith('no ') or r.startswith('ERR') or r.startswith('upd-ERR'):
                print('  档 %d: %s' % (v, str(r)[:120]))
                continue
            d = json.loads(r)
            g = d.get('g') or {}
            b23 = (g.get('TouchDrag23') or {}).get('bb')
            op23 = (g.get('TouchDrag23') or {}).get('op')
            vis23 = (g.get('TouchDrag23') or {}).get('vis')
            rows.append((v, d.get('arrRead'), d.get('pvec'), op23, vis23, b23))
            print('  档 %-2d arrRead=%-6s pvec=%-12s d23:op=%-5s vis=%-6s bb=%s'
                  % (v, d.get('arrRead'), d.get('pvec'), op23, vis23, b23))
            # 截图指纹
            try:
                shot = tab.cmd('Page.captureScreenshot', {'format': 'png'})
                raw = base64.b64decode(shot['data'])
                h = hashlib.sha256(raw).hexdigest()[:12]
                print('        画面指纹=%s (%d bytes)' % (h, len(raw)))
            except Exception:
                pass

        print()
        print('  === 判定 ===')
        byv = {v: (pv, op, vis, bb) for v, _a, pv, op, vis, bb in rows}
        for a, b in ((4, 1), (5, 2), (6, 3), (7, 4)):
            if a in byv and b in byv:
                same_pvec = byv[a][0] == byv[b][0]
                same_shape = byv[a][1:] == byv[b][1:]
                print('    档%d vs 档%d: 参数向量相同=%s  形态相同=%s' % (a, b, same_pvec, same_shape))
        if 3 in byv:
            for a in (4, 5, 6):
                if a in byv:
                    same3 = byv[a][1:] == byv[3][1:]
                    print('    档%d vs 档3（钳制假设）: 形态相同=%s' % (a, same3))
    finally:
        tab.close()


if __name__ == '__main__':
    main()
