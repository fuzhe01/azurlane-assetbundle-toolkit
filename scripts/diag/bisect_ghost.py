"""bisect_ghost.py — 在已定位的渲染类内二分，找出画面上那块异常区域的载体 drawable。

## 前置事实链（2026-11-18，全部可复现）
```
1. `feiteliekaer_4` 的 `idle16`（以及 touch_drag47 播放期间的短暂状态）会出现
   「角色消失 + 画面中央一块灰色噪点方块」
2. 按渲染通路整类关闭（classify_ghost_path.py，目标状态 idle16）：
     关 normal          色差 232  梯度 7.73 → 2.98（-61%）   ← 只有它有效
     关 multiplicative  色差 24   梯度 7.73 → 9.00（反而升高）
     关 hasMasked       色差 8    梯度 7.73 → 5.48
     关 maskDraw        色差 1    梯度 7.73 → 7.77
     关 additive        色差 3    梯度 7.73 → 7.74
     关 ALL             色差 222  梯度 7.73 → 0.61
   ⇒ 灰块由 **normal 类绘制**产生
3. 单次测量的噪声极大：同一配置重复 6 次，梯度 3.33~7.68，极差 **85%**
   ⇒ 任何"压一次测一次"的二分都会被噪声吞掉
```

## 本脚本的关键设计：成对测量消相位漂移
```
每一轮不做「压前半 → 测」再「压后半 → 测」，而是**交替重复 K 轮**：
    for k in 1..K:  压前半 → 测 gA[k]
    for k in 1..K:  压后半 → 测 gB[k]
取**中位数** mA / mB 再比较。
理由：循环待机的相位漂移对 A、B 两组的期望相同，
      交替采样 + 取中位数把漂移变成共模噪声，差分后自然抵消。
判据：载体所在的那一半被压制 ⇒ 灰块消失 ⇒ 梯度更低 ⇒ 该半为候选。
```

## 用法
```
py -3 scripts/diag/bisect_ghost.py --ship feiteliekaer_4 --clip idle16 --k 5
```
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：成对交替采样有效（前 7 轮信号强），但最后一轮收敛到 [1637..1640] 换会话后复现失败 ⇒ 收敛不准
详见 docs/DIAG_feiteliekaer_4_ghost_20261118.md 的「已否证假设」表。

"""
import argparse
import json
import os
import statistics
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

# 钩子：只跳过 normal 类里、index ∈ 候选集的绘制
HOOK = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const r=im.renderer;
  if(!r||typeof r.drawMesh!=='function') return 'no-drawMesh';
  if(r.__bgHook) return 'already';
  window.__bgSet={}; window.__bgHit=0;
  const orig=r.drawMesh.bind(r);
  r.drawMesh=function(t,ic,vc,ia,va,ua,op,bl,inv){
    let isNormal=false;
    try{
      const forMask=!!(r.getClippingContextBufferForMask&&r.getClippingContextBufferForMask());
      isNormal = !forMask && ((bl|0)===0);
    }catch(e){}
    if(isNormal && window.__bgSet[(r._drawableIndex|0)]){
      window.__bgHit++; return;
    }
    return orig(t,ic,vc,ia,va,ua,op,bl,inv);
  };
  r.__bgHook=1;
  return 'hooked';
}catch(e){return 'err:'+e}})()"""

SET = r"""(function(a){window.__bgSet={};(a||[]).forEach(function(i){window.__bgSet[i]=1;});window.__bgHit=0;return 'ok';})(%s)"""


def grad(path, rect, rel):
    from PIL import Image
    im = Image.open(path).convert('L')
    W, H = im.size
    x0 = int(max(0, min(W - 2, rect['x'] + rect['w'] * rel[0])))
    y0 = int(max(0, min(H - 2, rect['y'] + rect['h'] * rel[1])))
    x1 = int(max(x0 + 2, min(W, rect['x'] + rect['w'] * rel[2])))
    y1 = int(max(y0 + 2, min(H, rect['y'] + rect['h'] * rel[3])))
    c = im.crop((x0, y0, x1, y1))
    w, h = c.size
    px = c.load()
    tot = 0; n = 0
    step = max(1, min(w, h) // 96)
    for y in range(0, h - 1, step):
        for x in range(0, w - 1, step):
            v = px[x, y]
            tot += abs(v - px[x + 1, y]) + abs(v - px[x, y + 1]); n += 2
    return tot / n if n else -1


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
    ap.add_argument('--clip', default='idle16')
    ap.add_argument('--zone', default='0.35,0.25,0.65,0.60')
    ap.add_argument('--k', type=int, default=5, help='每一半重复采样次数（取中位数）')
    ap.add_argument('--wait', type=float, default=0.9)
    ap.add_argument('--rounds', type=int, default=9)
    a = ap.parse_args()
    rel = tuple(float(x) for x in a.zone.split(','))
    outdir = os.path.join(ROOT, '.diag', 'bg')
    os.makedirs(outdir, exist_ok=True)

    print('=== 消相位漂移二分  %s / %s  K=%d ===' % (a.ship, a.clip, a.k))
    print('目标区域（相对 canvas）= %s' % (rel,))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='bg')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        rect = json.loads(pg.ev(RECT_JS))
        print('装钩子:', pg.ev(HOOK))
        # 进入目标状态（循环待机，会一直保持）
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
        time.sleep(2.0)

        def sample(ids, tag, k):
            out = []
            pg.ev(SET % json.dumps(ids))
            for j in range(k):
                time.sleep(a.wait)
                p = os.path.join(outdir, '%s_%d.png' % (tag, j))
                pg.shot(p)
                out.append(grad(p, rect, rel))
            return out

        # 基线（不压制）也要成对采，用来确认噪声量级
        gbase = sample([], 'base', a.k)
        mb = statistics.median(gbase)
        print('基线（不压制）  各次=%s  中位=%.2f  极差=%.0f%%' % (
            [round(x, 2) for x in gbase], mb, (max(gbase) - min(gbase)) / mb * 100 if mb else 0))

        vis = json.loads(pg.ev(r"""(function(){try{
          const cm=window.__l2ModelRef().internalModel.coreModel; const n=cm.getDrawableCount();
          const o=[];
          for(var i=0;i<n;i++){ let v=false,op=0;
            try{v=!!cm.getDrawableDynamicFlagIsVisible(i);}catch(e){}
            try{op=cm.getDrawableOpacity(i);}catch(e){}
            if(v&&op>0.02) o.push(i); }
          return JSON.stringify(o);
        }catch(e){return '[]'}})()"""))
        cand = list(vis)
        print('候选（可见 drawable）= %d' % len(cand))

        for rnd in range(1, a.rounds + 1):
            if len(cand) <= 3:
                break
            half = len(cand) // 2
            A, B = cand[:half], cand[half:]
            gA = sample(A, 'r%da' % rnd, a.k)
            gB = sample(B, 'r%db' % rnd, a.k)
            mA, mB = statistics.median(gA), statistics.median(gB)
            # 载体在哪一半：压制它 ⇒ 灰块消失 ⇒ 梯度更低
            pick = A if mA < mB else B
            print('  轮%2d 压A(%3d) 中位=%5.2f %s | 压B(%3d) 中位=%5.2f %s ⇒ 载体在 %s' % (
                rnd, len(A), mA, [round(x, 1) for x in gA], len(B), mB,
                [round(x, 1) for x in gB], 'A' if pick is A else 'B'))
            cand = pick

        print()
        print('=== 收敛到 %d 个候选 ===' % len(cand))
        # 收敛后逐个复核（同样成对采样）
        results = []
        for i in cand:
            g = sample([i], 'one_%d' % i, a.k)
            results.append((i, statistics.median(g), g))
        results.sort(key=lambda x: x[1])
        for i, m, g in results:
            print('   idx=%-5d 中位=%-6.2f 各次=%s  %s' % (
                i, m, [round(x, 1) for x in g],
                '← 压制后最平滑（候选载体）' if m == results[0][1] else ''))
        # 阴性：压一个候选外的可见件
        others = [x for x in vis if x not in cand][:1]
        for i in others:
            g = sample([i], 'neg_%d' % i, a.k)
            print('   阴性 idx=%-5d 中位=%-6.2f 各次=%s' % (i, statistics.median(g), [round(x, 1) for x in g]))

        outp = os.path.join(ROOT, '.diag', 'bisect_ghost_%s.json' % a.ship)
        json.dump({'ship': a.ship, 'clip': a.clip, 'zone': rel, 'base_median': mb,
                   'candidates': [{'idx': i, 'median': m} for i, m, _ in results]},
                  open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('清单: %s' % outp)
        return 0
    finally:
        try:
            pg.ev(SET % '[]')
        except Exception:
            pass
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
