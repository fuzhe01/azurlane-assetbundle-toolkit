#!/usr/bin/env python3
"""ougen_8 分屏线：像素实测 vs 页面公式 —— 判定 splitScreenX 的坐标系偏移。

做法：把 Param373 扫 0/5/10/15/20，每档截图；在固定行带内找**最强竖直边**（分屏线就是遮罩
边界，是一条几乎竖直的硬边），得到「参数 → 屏幕 x」的实测曲线。
同时页面上按两种公式算预测值：
  A 现状公式：(vx + cux/2) * ppu * scale + mdl.x          ← splitScreenX 用的
  B 中心原点：  vx * ppu * scale + mdl.x                  ← 若 internalModel 局部原点在中心
只读（结束复原）。输出 .diag/split_ougen_formula.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402
from PIL import Image  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'
D = os.path.join(ROOT, '.diag')

SETP = """(()=>{try{ const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373', %s); c.update();
  const i=c.getParameterIndex('Param373');
  return String(+c.getParameterValueByIndex(i).toFixed(3));
}catch(e){return 'ERR '+e}})()"""


def edge_at(im, y0, y1, xlo, xhi):
    """行带内逐列求竖直梯度绝对值之和，取最大列（= 最强竖直边）。"""
    g = im.convert('L')
    px = g.load()
    W, H = g.size
    best, bx = -1, None
    scores = []
    for x in range(max(2, xlo), min(W - 2, xhi)):
        s = 0
        for y in range(y0, min(H, y1)):
            s += abs(px[x + 1, y] - px[x - 1, y])
        scores.append((s, x))
        if s > best:
            best, bx = s, x
    scores.sort(reverse=True)
    return bx, best, scores[:5]


def main():
    pg = None
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splformula%d' % attempt)
            t0 = time.time()
            ok = False
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    ok = True
                    break
                time.sleep(0.5)
            if ok:
                break
            raise RuntimeError('模型未就位')
        except Exception as e:  # noqa: BLE001
            print('开页尝试 %d 失败: %s' % (attempt + 1, str(e)[:120]))
            time.sleep(2.5)
            pg = None
    if pg is None:
        raise RuntimeError('开页失败')
    time.sleep(3.0)

    # 页面几何常量
    geo = json.loads(pg.ev("""JSON.stringify((()=>{const m=window.__l2ModelRef();
      const im=m.internalModel; const r=document.querySelector('#l2wrap')||document.querySelector('canvas');
      const q=document.querySelector('canvas').getBoundingClientRect();
      return {mdlX:m.x, mdlY:m.y, sx:m.scale.x, sy:m.scale.y, ppu:im.pixelsPerUnit,
              imW:im.width, imH:im.height, canvas:{l:q.left,t:q.top,w:q.width,h:q.height},
              wrap:{l:r.getBoundingClientRect().left,t:r.getBoundingClientRect().top,
                    w:r.getBoundingClientRect().width,h:r.getBoundingClientRect().height}}})())"""))
    print('geo', json.dumps(geo, ensure_ascii=False))

    ppu = geo['ppu']; cux = geo['imW'] / ppu; cuy = geo['imH'] / ppu
    s = geo['sx']; mx = geo['mdlX']; my = geo['mdlY']

    rows = []
    for p in (0, 5, 10, 15, 20):
        pg.ev(SETP % p)
        time.sleep(0.5)
        f = os.path.join(D, 'split_formula_%02d.png' % p)
        pg.shot(f)
        im = Image.open(f)
        W, H = im.size
        y0, y1 = int(H * 0.42), int(H * 0.50)
        bx, mag, top = edge_at(im, y0, y1, int(W * 0.10), int(W * 0.95))
        # 页面预测（cy = 行带中心）
        cy = (y0 + y1) // 2
        pred = json.loads(pg.ev("""JSON.stringify((()=>{const m=window.__l2ModelRef();
          const im=m.internalModel, c=im.coreModel;
          const d=window.__l2SplitDbg(%d);
          return {sx: d&&d[1]? d[1].sx : null, cur: d&&d[1]? d[1].cur : null};})())""" % cy))
        rows.append({'p': p, 'edgeX': bx, 'mag': mag, 'top5': top, 'cy': cy,
                     'pageSx': (pred or {}).get('sx')})
        print('p=%-3s edgeX=%-5s mag=%-6s pageSx=%s' % (p, bx, mag, (pred or {}).get('sx')))

    # 预测：用实测边的映射反解
    # A 现状：x = mx + (V + cux/2)*ppu*s ；B 中心：x = mx + V*ppu*s + (cux/2)*ppu*s*??
    out = {'geo': geo, 'rows': rows,
           'note': 'A=现状公式(含+cux/2)；B=中心原点(不含+cux/2)'}

    # 用 mask 左边界两端顶点算两种预测，在 cy 处插值
    pr = json.loads(pg.ev("""JSON.stringify((()=>{const m=window.__l2ModelRef();
      const im=m.internalModel, c=im.coreModel;
      const ppu=im.pixelsPerUnit, cux=im.width/ppu, cuy=im.height/ppu, s=m.scale.x;
      const cy=%d;
      const Vy = cuy/2 - ((cy - 0) - m.y)/(ppu*s);
      const c2=im.coreModel; const idx=633;
      const snap=(v)=>{ c2.setParameterValueById('Param373',v); c2.update();
        const p=c2.getDrawableVertexPositions(idx); const o=[];
        for(let k=0;k+1<p.length;k+=2) o.push([p[k],p[k+1]]); return o; };
      const save=+c2.getParameterValueByIndex(c2.getParameterIndex('Param373'));
      const A=snap(0), B=snap(20);
      c2.setParameterValueById('Param373',save); c2.update();
      const pick=(V)=>{const o=V.map((q,i)=>[q[0],i]).sort((a,b)=>a[0]-b[0]).slice(0,2).map(z=>z[1]);
                       return o.map(i=>({x:V[i][0],y:V[i][1]}));};
      const la=pick(A), lb=pick(B);
      const ex=(pts)=>{const [p0,p1]=pts; const dy=p1.y-p0.y;
        const k=Math.abs(dy)<1e-9?0:(Vy-p0.y)/dy;
        return p0.x+(p1.x-p0.x)*Math.max(0,Math.min(1,k));};
      const xa=ex(la), xb=ex(lb);
      return {Vy:Vy, xaV:xa, xbV:xb,
              A0:  (%d) + (xa + cux/2)*ppu*s, A20: (%d) + (xb + cux/2)*ppu*s,
              B0:  (%d) + xa*ppu*s,          B20: (%d) + xb*ppu*s,
              cux:cux, ppu:ppu, s:s, cw:im.width, ch:im.height};})())"""
                       % (cy, mx, mx, mx, mx)))
    out['predict'] = pr
    out['predict']['cy'] = cy
    print('predict', json.dumps(pr, ensure_ascii=False))

    pg.ev(SETP % 0)
    p = os.path.join(D, 'split_ougen_formula.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()
