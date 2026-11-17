"""classify_ghost_path.py — 按「渲染通路」整类关闭，定位视觉异常走哪条路。

## 为什么需要这一步（2026-11-18 的教训）
对 `feiteliekaer_4 / touch_drag47` 那块灰块，我连续猜了 4 次载体全错：
```
① 面积大+半透明 ⇒ 1121        → 压制后灰块仍在
② 同上的 1123                 → 仍在
③ 遮罩缓冲泄漏（关 clippingManager）→ 仪器失效，数据无效
④ 对 1651 个可见件二分（梯度判据）  → 收敛到 1639/1640，压制后梯度反而上升
```
根因：**每一类视觉异常走的渲染通路不同**，猜单个 drawable 等于在错误的类里找。

## 做法：不猜 drawable，只关通路
`drawMesh(textureNo, indexCount, vertexCount, indexArray, vertexArray, uvArray,
          opacity, colorBlendMode, invertedMask)` —— 每个 drawable 每次绘制都过这里。
渲染器另有两条互斥分支：
```
getClippingContextBufferForMask() != null  ⇒ 本帧是「画遮罩缓冲」（to 离屏纹理）
否则 = 正常绘制，按 colorBlendMode 分 Normal(0)/Additive(1)/Multiplicative(2)
且 getClippingContextBufferForDraw() != null ⇒ 该 drawable 带遮罩采样
```
⇒ 六类，互不重叠：`maskDraw` / `normal` / `additive` / `multiplicative` / `masked` / 全部

## 判据（每条道独立截一张，不压制任何具体 drawable）
```
对每一类 K：在 drawMesh 里把 K 的绘制改成 return（不画）
  ⇒ 若灰块消失 ⇒ 灰块由 K 类绘制产生
  ⇒ 若灰块仍在 ⇒ 排除 K
最后：全关 ⇒ 灰块必消失（证明"确实是模型画的"，阴性方向）
```
每类都与「基线（不关）」比**目标区域**的 3x3 均值 + 逐像素哈希。
⚠️ 判据只量灰块所在区域（相对坐标），不做全图平均 —— 否则角色消失会淹没它。

## 用法
```
py -3 scripts/diag/classify_ghost_path.py --ship feiteliekaer_4 --clip touch_drag47
py -3 scripts/diag/classify_ghost_path.py --ship feiteliekaer_4 --clip touch_drag47 --zone 0.35,0.25,0.65,0.60
```
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')

RECT_JS = r"""(()=>{try{
  const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'no-canvas'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

# 装钩子：按类别跳过绘制。类别字符串由 SET 切换，钩子只装一次。
HOOK = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const r=im.renderer;
  if(!r||typeof r.drawMesh!=='function') return 'no-drawMesh';
  if(r.__clsHook) return 'already';
  window.__clsSkip='';
  window.__clsCount={};
  const orig=r.drawMesh.bind(r);
  r.drawMesh=function(textureNo,indexCount,vertexCount,indexArray,vertexArray,uvArray,
                       opacity,colorBlendMode,invertedMask){
    let cat;
    try{
      const forMask = !!(r.getClippingContextBufferForMask && r.getClippingContextBufferForMask());
      if(forMask) cat='maskDraw';
      else{
        const bm = colorBlendMode|0;
        const base = bm===1?'additive':(bm===2?'multiplicative':'normal');
        const masked = !!(r.getClippingContextBufferForDraw && r.getClippingContextBufferForDraw());
        cat = masked ? (base+'+masked') : base;
      }
    }catch(e){ cat='unknown'; }
    window.__clsCount[cat]=(window.__clsCount[cat]||0)+1;
    const sk=window.__clsSkip;
    if(sk==='ALL') return;
    if(sk && (sk===cat || sk==='hasMasked' && cat.indexOf('+masked')>=0)) return;
    return orig(textureNo,indexCount,vertexCount,indexArray,vertexArray,uvArray,
                opacity,colorBlendMode,invertedMask);
  };
  r.__clsHook=1;
  return 'hooked';
}catch(e){return 'err:'+e}})()"""

SETSKIP = r"""(function(k){try{ window.__clsSkip=k||''; window.__clsCount={}; return 'skip='+(k||'(none)'); }catch(e){return 'e'}})(%s)"""


def setskip_expr(k):
    return SETSKIP % json.dumps(k or '')

# 目标区域：3x3 均值 + 32x32 指纹 + 局部梯度（灰块=高频噪点 ⇒ 梯度高）
def region_metric(path, rect, rel):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    W, H = im.size
    x0 = rect['x'] + rect['w'] * rel[0]; y0 = rect['y'] + rect['h'] * rel[1]
    x1 = rect['x'] + rect['w'] * rel[2]; y1 = rect['y'] + rect['h'] * rel[3]
    x0 = int(max(0, min(W - 2, x0))); x1 = int(max(x0 + 2, min(W, x1)))
    y0 = int(max(0, min(H - 2, y0))); y1 = int(max(y0 + 2, min(H, y1)))
    crop = im.crop((x0, y0, x1, y1))
    cells = []
    w, h = crop.size
    for gy in range(3):
        for gx in range(3):
            a = x0 + w * gx // 3; b = x0 + w * (gx + 1) // 3
            c = y0 + h * gy // 3; d = y0 + h * (gy + 1) // 3
            if b <= a or d <= c:
                cells.append([0, 0, 0]); continue
            cells.append(list(im.crop((a, c, b, d)).resize((1, 1), Image.BOX).getpixel((0, 0))))
    g = im.convert('L')
    gc = g.crop((x0, y0, x1, y1))
    gw, gh = gc.size
    px = gc.load()
    tot = 0; n = 0
    step = max(1, min(gw, gh) // 96)
    for y in range(0, gh - 1, step):
        for x in range(0, gw - 1, step):
            v = px[x, y]
            tot += abs(v - px[x + 1, y]) + abs(v - px[x, y + 1]); n += 2
    grad = tot / n if n else -1
    # 全区域指纹（32x32），用于发现"均值相同但内容不同"
    sm = crop.resize((32, 32), Image.BOX)
    hs = 0
    for p in sm.getdata():
        hs = (hs * 131 + p[0] * 7 + p[1] * 13 + p[2] * 29) & 0xFFFFFFFF
    return {'cells': cells, 'grad': round(grad, 2), 'hash': hs}


def maxdiff(a, b):
    if not a or not b:
        return -1
    m = 0
    for x, y in zip(a['cells'], b['cells']):
        m = max(m, max(abs(x[i] - y[i]) for i in range(3)))
    return m


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--clip', default='touch_drag47')
    ap.add_argument('--zone', default='0.35,0.25,0.65,0.60')
    ap.add_argument('--wait', type=float, default=2.2)
    a = ap.parse_args()
    rel = tuple(float(x) for x in a.zone.split(','))

    classes = ['maskDraw', 'normal', 'additive', 'multiplicative', 'hasMasked', 'ALL']
    print('=== 按渲染通路分类排除  %s / %s ===' % (a.ship, a.clip))
    print('目标区域（相对 canvas）= %s' % (rel,))

    outdir = os.path.join(ROOT, '.diag', 'cls')
    os.makedirs(outdir, exist_ok=True)

    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='cls')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        rect = json.loads(pg.ev(RECT_JS))
        h = pg.ev(HOOK)
        print('装钩子: %s' % h)
        if h not in ('hooked', 'already'):
            return 1

        def run(skip, tag):
            pg.ev(setskip_expr(skip))
            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
            time.sleep(0.7)
            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            time.sleep(a.wait)
            p = os.path.join(outdir, '%s.png' % tag)
            pg.shot(p)
            cnt = pg.ev("(function(){try{return JSON.stringify(window.__clsCount||{});}catch(e){return '{}'}})()")
            return region_metric(p, rect, rel), p, cnt

        base, pb, cnt = run('', 'base')
        print('基线      grad=%s  绘制分布=%s' % (base['grad'], cnt))
        print('        cells=%s' % (base['cells'],))

        # 该动作下每类实际画了多少（证明分类钩子不是空转）
        print()
        print('--- 逐类关闭 ---')
        rows = []
        for k in classes:
            m, p, c = run(k, k)
            d = maxdiff(base, m)
            dg = (base['grad'] - m['grad'])
            rows.append((k, d, dg, m['grad'], p))
            print('  关 %-16s 色差=%-4d 梯度=%-6s (基线-%s)  剩余绘制=%s' % (
                k, d, m['grad'], base['grad'], c))

        allrow = next((r for r in rows if r[0] == 'ALL'), None)
        print()
        print('--- 结论 ---')
        if allrow and allrow[1] <= 6:
            print('⚠️ 全关也没变化 ⇒ 灰块不是模型画的（另有来源，或钩子没生效）')
        elif allrow:
            print('✅ 全关有显著变化（%d）⇒ 灰块确实由模型绘制产生，下面看是哪一类' % allrow[1])
            single = [(k, d, dg) for k, d, dg, _, _ in rows if k != 'ALL' and d > 20]
            if single:
                single.sort(key=lambda x: -x[1])
                for k, d, dg in single:
                    print('   ⭑ %-16s 色差 %-4d 梯度变化 %+.1f ⇒ 该类参与了灰块' % (k, d, dg))
            else:
                print('   ⚠️ 没有任何单独一类能显著改变 ⇒ 灰块由多类叠加，或判据区域取偏了')
                print('      （下一步：缩小 --zone 到灰块精确边界）')
        return 0
    finally:
        try:
            pg.ev(setskip_expr(''))
        except Exception:
            pass
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
