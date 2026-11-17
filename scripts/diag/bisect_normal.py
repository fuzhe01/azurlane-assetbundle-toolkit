"""bisect_normal.py — 在已确定的 `normal` 绘制类里二分，精确到单个 drawable。

## 前置（2026-11-18 `classify_ghost_path.py` 的决定性结果）
```
关 normal          色差 232  梯度 7.86 → 2.97（-62%）  ← 灰块在这里
关 multiplicative  色差 28   梯度 7.86 → 6.97
关 hasMasked       色差 32   梯度 7.86 → 6.20
关 maskDraw        色差 16   梯度 7.86 → 6.21
关 additive        色差 12   梯度 7.86 → 5.77
关 ALL             色差 222  梯度 7.86 → 0.61
```
⇒ 灰块由 **normal 通路**绘制（同时被 `+masked` / `multiplicative` 轻微影响，
   因为它们也参与该区）。前四轮猜单 drawable 全错，就是因为没先定通路。

## 做法：在 normal 类内二分
```
钩子记录「当前正在画的是哪个 drawable」（renderer._drawableIndex，实测为 number）
只在 cat==='normal' 时判断 index 是否在候选集内 ⇒ 在则跳过绘制
二分沿用"集合减半"逻辑，判据 = 目标区梯度下降比例
```
判据门槛：梯度下降 ≥ 25% 才算"载体在这一半"。
阴性对照：最后用「压一个随机的、已知不参与的原件」验证判据不瞎报。

## 用法
```
py -3 scripts/diag/bisect_normal.py --ship feiteliekaer_4 --clip touch_drag47
```
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：在 normal 类内二分，但每轮只测一次 ⇒ 第 2 轮起全被相位漂移吞掉
详见 docs/DIAG_feiteliekaer_4_ghost_20261118.md 的「已否证假设」表。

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

HOOK = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const r=im.renderer;
  if(!r||typeof r.drawMesh!=='function') return 'no-drawMesh';
  if(r.__bnHook) return 'already';
  window.__bnSet={};
  window.__bnHit=0;
  window.__bnCount=0;
  const orig=r.drawMesh.bind(r);
  r.drawMesh=function(textureNo,indexCount,vertexCount,indexArray,vertexArray,uvArray,
                       opacity,colorBlendMode,invertedMask){
    let cat='?';
    try{
      const forMask=!!(r.getClippingContextBufferForMask&&r.getClippingContextBufferForMask());
      cat = forMask?'maskDraw':((colorBlendMode|0)===1?'additive':((colorBlendMode|0)===2?'multiplicative':'normal'));
    }catch(e){}
    if(cat==='normal'){
      const idx=r._drawableIndex|0;
      window.__bnCount++;
      if(window.__bnSet[idx]){ window.__bnHit++; return; }
    }
    return orig(textureNo,indexCount,vertexCount,indexArray,vertexArray,uvArray,
                opacity,colorBlendMode,invertedMask);
  };
  r.__bnHook=1;
  return 'hooked';
}catch(e){return 'err:'+e}})()"""

SET = r"""(function(a){try{ window.__bnSet={}; (a||[]).forEach(function(i){window.__bnSet[i]=1;}); window.__bnHit=0; window.__bnCount=0; return 'set:'+(a||[]).length; }catch(e){return 'e'}})(%s)"""


def region_metric(path, rect, rel):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    W, H = im.size
    x0 = rect['x'] + rect['w'] * rel[0]; y0 = rect['y'] + rect['h'] * rel[1]
    x1 = rect['x'] + rect['w'] * rel[2]; y1 = rect['y'] + rect['h'] * rel[3]
    x0 = int(max(0, min(W - 2, x0))); x1 = int(max(x0 + 2, min(W, x1)))
    y0 = int(max(0, min(H - 2, y0))); y1 = int(max(y0 + 2, min(H, y1)))
    g = im.convert('L').crop((x0, y0, x1, y1))
    gw, gh = g.size
    px = g.load()
    tot = 0; n = 0
    step = max(1, min(gw, gh) // 96)
    for y in range(0, gh - 1, step):
        for x in range(0, gw - 1, step):
            v = px[x, y]
            tot += abs(v - px[x + 1, y]) + abs(v - px[x, y + 1]); n += 2
    return round(tot / n, 3) if n else -1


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
    ap.add_argument('--wait', type=float, default=2.0)
    ap.add_argument('--drop', type=float, default=0.25)
    a = ap.parse_args()
    rel = tuple(float(x) for x in a.zone.split(','))
    outdir = os.path.join(ROOT, '.diag', 'bn')
    os.makedirs(outdir, exist_ok=True)

    print('=== normal 类内二分  %s / %s ===' % (a.ship, a.clip))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='bn')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        rect = json.loads(pg.ev(RECT_JS))
        print('装钩子:', pg.ev(HOOK))

        def measure(ids, tag):
            pg.ev(SET % json.dumps(ids))
            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
            time.sleep(0.7)
            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            time.sleep(a.wait)
            p = os.path.join(outdir, '%s.png' % tag)
            pg.shot(p)
            gr = region_metric(p, rect, rel)
            hit = pg.ev("(function(){try{return String(window.__bnHit||0);}catch(e){return '-1'}})()")
            return gr, p, hit

        g0, p0, _ = measure([], 'base')
        print('基线梯度 = %s   %s' % (g0, p0))

        # 该动作下 normal 类实际绘制的 drawable 全集
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
        time.sleep(0.7)
        pg.ev(SET % json.dumps([]))
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
        time.sleep(a.wait)
        # 用一次「压制一个不存在的 idx」把 normal 出现过的 index 全记下来
        seen = pg.ev(r"""(function(){try{
          const im=window.__l2ModelRef().internalModel; const cm=im.coreModel;
          const n=cm.getDrawableCount(); const out=[];
          for(var i=0;i<n;i++){
            let vis=false,op=0;
            try{vis=!!cm.getDrawableDynamicFlagIsVisible(i);}catch(e){}
            try{op=cm.getDrawableOpacity(i);}catch(e){}
            if(vis&&op>0.02) out.push(i);
          }
          return JSON.stringify(out);
        }catch(e){return '[]'}})()""")
        cand = json.loads(seen) if isinstance(seen, str) else []
        print('候选（可见 drawable）= %d' % len(cand))
        if not cand:
            print('❌ 取不到候选')
            return 1

        for rnd in range(1, 12):
            if len(cand) <= 2:
                break
            half = len(cand) // 2
            part = cand[:half]
            g, p, hit = measure(part, 'r%d' % rnd)
            drop = (g0 - g) / g0 if g0 else 0
            ishit = drop >= a.drop
            print('  轮%2d 压 %4d 个(实际命中 %s 次) 梯度=%-6s 降幅=%+.1f%% ⇒ %s' % (
                rnd, len(part), hit, g, drop * 100, '载体在本半' if ishit else '在另一半'))
            if ishit:
                cand = part; g0 = g
            else:
                cand = cand[half:]

        print()
        print('=== 收敛候选 %d ===' % len(cand))
        # 单点复核
        singles = []
        for i in cand:
            g, p, hit = measure([i], 'one_%d' % i)
            drop = (g0 - g) / g0 if g0 else 0
            singles.append((i, g, drop, p, hit))
            print('   idx=%-5d 梯度=%-6s 降幅=%+.1f%%  %s' % (i, g, drop * 100, p))
        # 阴性：压一个不在候选里的
        others = [x for x in json.loads(seen) if x not in cand][:1]
        for i in others:
            g, p, hit = measure([i], 'neg_%d' % i)
            drop = (g0 - g) / g0 if g0 else 0
            print('   阴性 idx=%-5d 梯度=%-6s 降幅=%+.1f%%  %s' % (i, g, drop * 100, p))

        outp = os.path.join(ROOT, '.diag', 'bisect_normal_%s.json' % a.ship)
        json.dump({'ship': a.ship, 'clip': a.clip, 'candidates': cand,
                   'singles': [{'idx': i, 'grad': g, 'drop': d} for i, g, d, _, _ in singles]},
                  open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('清单: %s' % outp)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
