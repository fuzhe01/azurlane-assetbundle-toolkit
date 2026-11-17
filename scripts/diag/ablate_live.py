"""ablate_live.py — 活体消融：在**自然播放**下持续压制某个 drawable，比画面。

## 为什么不用「冻结帧 + 手动 tick」消融（2026-11-18 实证否证）
试过三版：
```
v1 app.ticker.stop()      → __l2AppRef 是 undefined，从未生效（h3≠h4，全是噪声）
v2 PIXI.Ticker.shared.stop() → 冻结确实生效（h3==h4），但改完状态后画面不动（没重绘）
v3 冻结 + update(t0) dt=0  → 重复 tick 可重复（h 恒等 ✅），但
                              M2 关遮罩 → M3 恢复 后**回不到基线**（差 24）
```
v3 失败的原因是**消融手段破坏了被恢复的状态**（`_clippingManager=null` 后重新
挂回来时 mask buffer 已失效，需要重新 initialize）。也就是说「顺手改一下再改回来」
在 Cubism 里不是无损操作。

## 正确做法（本项目已验证的模式：cmp_drawable_opacity.py）
```
1. 不冻结，让页面自然播放（自然播放才是产品真实行为化）
2. 用 ticker 回调**每帧压制**目标 drawable 的 opacity ⇒ 比"改一次"稳，
   因为 loadParameters 每帧都会把值写回来，改一次会被立刻覆盖
3. 连续采样 N 帧，用「逐帧 3x3 网格均值的中位数」当统计量（抗单帧抖动）
4. 判据：压制组的统计量与基线组的差 > 阈值，且**重复运行结论一致**
```
阴性对照：同样手法压制一个无关小件，差必须显著更小。

## 用法
```
py -3 scripts/diag/ablate_live.py --ship feiteliekaer_4 --clip touch_drag50 \
    --pos 1121,1123 --neg 92 --n 6
```
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：成对采样仍受循环待机相位漂移影响，阴性对照也报 116（与阳性同量级）⇒ 无区分力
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

# 安装/卸载「每帧压制」：ticker 优先级取极高，保证在 model.update 之后执行
INSTALL = r"""(()=>{try{
  if(!window.PIXI||!PIXI.Ticker) return 'no-pixi';
  if(window.__abTick){ PIXI.Ticker.shared.remove(window.__abTick); window.__abTick=null; }
  var ids=(%s);
  if(!ids.length) return 'cleared';
  var tick=function(){
    try{
      var cm=window.__l2ModelRef().internalModel.coreModel;
      var dr=(cm._model||cm).drawables;
      for(var k=0;k<ids.length;k++){ dr.opacities[ids[k]]=0; }
    }catch(e){}
  };
  window.__abTick=tick;
  /* 优先级 1e6：数值越大越后执行（PIXI 6 是升序执行） */
  PIXI.Ticker.shared.add(tick, null, 1000000);
  return 'installed:'+ids.join(',');
}catch(e){return 'err:'+e}})()"""

CLEAR = r"""(()=>{try{
  if(window.__abTick&&window.PIXI&&PIXI.Ticker){ PIXI.Ticker.shared.remove(window.__abTick); window.__abTick=null; }
  return 'cleared';
}catch(e){return 'err:'+e}})()"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def grid_of(pg, path):
    """截 CDP 图 → canvas 区的 3x3 均值 + 逐像素哈希"""
    from PIL import Image
    rect = json.loads(pg.ev(RECT_JS))
    if not rect or rect.get('err'):
        return None
    pg.shot(path)
    im = Image.open(path).convert('RGB')
    W, H = im.size
    x0 = int(max(0, rect['x'])); y0 = int(max(0, rect['y']))
    x1 = int(min(W, rect['x'] + rect['w'])); y1 = int(min(H, rect['y'] + rect['h']))
    if x1 <= x0 or y1 <= y0:
        return None
    cells = []
    for gy in range(3):
        for gx in range(3):
            a = x0 + (x1 - x0) * gx // 3; b = x0 + (x1 - x0) * (gx + 1) // 3
            c = y0 + (y1 - y0) * gy // 3; d = y0 + (y1 - y0) * (gy + 1) // 3
            if b <= a or d <= c:
                cells.append([0, 0, 0]); continue
            cells.append(list(im.crop((a, c, b, d)).resize((1, 1), Image.BOX).getpixel((0, 0))))
    return cells


def sample(pg, n, tag, keep):
    """连续取 n 帧，返回逐格的中位数（抗单帧抖动）"""
    frames = []
    for k in range(n):
        p = os.path.join(ROOT, '.diag', 'ab_live_%s_%d.png' % (tag, k))
        c = grid_of(pg, p)
        if c:
            frames.append(c)
        if not keep:
            try:
                os.remove(p)
            except Exception:
                pass
        time.sleep(0.12)
    if not frames:
        return None
    out = []
    for gi in range(len(frames[0])):
        med = []
        for ch in range(3):
            med.append(int(statistics.median(f[gi][ch] for f in frames)))
        out.append(med)
    return out


def maxdiff(a, b):
    if not a or not b:
        return -1
    m = 0
    for x, y in zip(a, b):
        m = max(m, max(abs(x[i] - y[i]) for i in range(3)))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--clip', default=None)
    ap.add_argument('--pos', default=None, help='阳性 idx，逗号分隔')
    ap.add_argument('--neg', default=None, help='阴性 idx，逗号分隔')
    ap.add_argument('--n', type=int, default=6)
    ap.add_argument('--settle', type=float, default=2.0)
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()

    pos = [int(x) for x in (a.pos or '').split(',') if x.strip().isdigit()]
    neg = [int(x) for x in (a.neg or '').split(',') if x.strip().isdigit()]

    print('=== 活体消融  %s  clip=%s  n=%d ===' % (a.ship, a.clip, a.n))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='al')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        if a.clip:
            r = pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            print('play %s => %s' % (a.clip, r))
        time.sleep(a.settle)

        # 重复性自检：连续两轮基线必须接近
        b1 = sample(pg, a.n, 'base1', a.keep)
        b2 = sample(pg, a.n, 'base2', a.keep)
        rep = maxdiff(b1, b2)
        print('重复性自检（两轮基线） 差=%s  %s' % (rep, '✅可重复' if 0 <= rep <= 6 else '⚠️抖动大'))
        base = b1

        print()
        print('--- 阳性 ---')
        posres = []
        for i in pos:
            r = pg.ev(INSTALL % ('[%d]' % i))
            time.sleep(a.settle * 0.6)
            z = sample(pg, a.n, 'p%d' % i, a.keep)
            d = maxdiff(base, z)
            pg.ev(CLEAR)
            time.sleep(0.3)
            posres.append((i, d))
            print('   idx=%-5d 压制后差=%-4d  (%s)' % (i, d, r))

        print('--- 阴性 ---')
        negres = []
        for i in neg:
            r = pg.ev(INSTALL % ('[%d]' % i))
            time.sleep(a.settle * 0.6)
            z = sample(pg, a.n, 'n%d' % i, a.keep)
            d = maxdiff(base, z)
            pg.ev(CLEAR)
            time.sleep(0.3)
            negres.append((i, d))
            print('   idx=%-5d 压制后差=%-4d  (%s)' % (i, d, r))

        # 恢复后必须回到基线
        pg.ev(CLEAR)
        time.sleep(a.settle * 0.8)
        back = sample(pg, a.n, 'restore', a.keep)
        dd = maxdiff(base, back)
        print()
        print('恢复后与基线差=%s  %s' % (dd, '✅ 无损' if 0 <= dd <= 8 else '⚠️ 有残留'))

        pmax = max((d for _, d in posres), default=0)
        nmax = max((d for _, d in negres), default=-1)
        print()
        print('--- 结论 ---')
        if pmax > 20 and pmax > nmax + 10 and 0 <= dd <= 8:
            print('✅ 成立：阳性 %d >> 阴性 %d，且恢复无损' % (pmax, nmax))
        elif pmax <= 8:
            print('❌ 否证：阳性几乎无影响（%d）⇒ 这些件不是画面异常源' % pmax)
        else:
            print('⚠️ 无区分力：阳性 %d / 阴性 %d / 恢复差 %d' % (pmax, nmax, dd))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
