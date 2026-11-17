"""probe_drag47_ghost.py — 定点验证：`feiteliekaer_4` 的 `touch_drag47` 里那块灰色方块是不是 idx=1121。

## 已确认的事实（2026-11-18）
```
idle 状态      ：角色正常（截图 .diag/g47_idle.png）
播 touch_drag47：角色消失 + 画面中央出现一块**灰色噪点方块**（.diag/g47_drag47.png）
两图差 27.16%（187995 px），包围盒 [218,78,1002,642]
```
同一动作下 drawable 状态（实测，`_d47.py`）：
```
t+1.2s  idx=1121 op=0.194 vis=true blend=2   ← 尺寸 588x440，画布仅 34x20 = 400 倍
t+2.5s  idx=1121 op=0.181 vis=true blend=2
t+4.0s  idx=1121 op=0.144 vis=true blend=2
```
⇒ idx=1121 是 `blend=2`（Multiplicative）且面积超画布 400 倍的巨型件，
  其 UV 跨度 0.347 x 0.089（**不是**单像素，所以画出来是「一段贴图」而不是纯色）。

## 本探针只做一件事：定点二分
```
S1  播 drag47，等到灰块出现，截 A
S2  对「只有一个 idx」的候选装每帧压制，立刻截 B（同一次播放内，不重播）
S3  只要 A 与 B 在**灰块包围盒内**的差异显著，就锁定该 idx
S4  逐个候选跑一遍 ⇒ 谁压制后灰块消失，谁就是元凶
```
阴性对照：压制一个已知无关的小件，灰块区域必须不变。
⚠️ 判据只量**灰块所在区域**（相对坐标），不做全图平均 —— 否则角色消失的差异会淹没它。

## 用法
```
py -3 scripts/diag/probe_drag47_ghost.py --clip touch_drag47 --cand 1121,1123,1109,0
```
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：定点压制 1121/1123 后灰块仍在 ⇒ 结论被反证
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

INSTALL = r"""(()=>{try{
  if(!window.PIXI||!PIXI.Ticker) return 'no-pixi';
  if(window.__abTick){ try{PIXI.Ticker.shared.remove(window.__abTick);}catch(e){} window.__abTick=null; }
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
  PIXI.Ticker.shared.add(tick, null, 1000000);
  return 'installed:'+ids.join(',');
}catch(e){return 'err:'+e}})()"""

CLEAR = r"""(()=>{try{
  if(window.__abTick&&window.PIXI&&PIXI.Ticker){ PIXI.Ticker.shared.remove(window.__abTick); window.__abTick=null; }
  return 'cleared';
}catch(e){return 'err:'+e}})()"""

# 读该 drawable 的当前顶点包围盒（模型单位），再用页面自己的换算取屏幕区
GEOM = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const cm=im.coreModel;
  var v=null; try{ v=cm.getDrawableVertexPositions(%d); }catch(e){}
  if(!v||v.length<8) return JSON.stringify({err:'no-verts'});
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(let k=0;k<v.length;k+=2){const x=v[k],y=v[k+1];
    if(!isFinite(x)||!isFinite(y))continue;
    if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;}
  return JSON.stringify({bx:[x0,y0,x1,y1],op:(function(){try{return cm.getDrawableOpacity(%d);}catch(e){return -1}})(),
    vis:(function(){try{return !!cm.getDrawableDynamicFlagIsVisible(%d);}catch(e){return false}})()});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def region_stats(path, rect, rel):
    """量 canvas 区里 rel 指定子区域的：均值 + 局部方差（噪点块方差高）+ 指纹"""
    from PIL import Image
    im = Image.open(path).convert('RGB')
    W, H = im.size
    cx = rect['x']; cy = rect['y']; cw = rect['w']; ch = rect['h']
    gx0 = cx + cw * rel[0]; gy0 = cy + ch * rel[1]
    gx1 = cx + cw * rel[2]; gy1 = cy + ch * rel[3]
    gx0 = max(0, min(W - 1, gx0)); gx1 = max(gx0 + 1, min(W, gx1))
    gy0 = max(0, min(H - 1, gy0)); gy1 = max(gy0 + 1, min(H, gy1))
    crop = im.crop((int(gx0), int(gy0), int(gx1), int(gy1)))
    small = crop.resize((32, 32), Image.BOX)
    px = list(small.getdata())
    n = len(px)
    mean = [sum(p[i] for p in px) / n for i in range(3)]
    var = sum((p[i] - mean[i]) ** 2 for p in px for i in range(3)) / (n * 3)
    hsh = 0
    for p in px:
        hsh = (hsh * 131 + p[0] * 7 + p[1] * 13 + p[2] * 29) & 0xFFFFFFFF
    return {'mean': [round(x, 1) for x in mean], 'std': round(var ** 0.5, 1), 'hash': hsh}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--clip', default='touch_drag47')
    ap.add_argument('--cand', default='1121,1123,1109,0')
    ap.add_argument('--zone', default='0.35,0.25,0.65,0.60', help='灰块区域（相对 canvas）')
    ap.add_argument('--wait', type=float, default=2.2)
    a = ap.parse_args()
    rel = tuple(float(x) for x in a.zone.split(','))
    cands = [int(x) for x in a.cand.split(',') if x.strip().isdigit()]

    print('=== 定点二分  %s / %s  区域=%s ===' % (a.ship, a.clip, rel))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='d47')
    outdir = os.path.join(ROOT, '.diag', 'd47')
    os.makedirs(outdir, exist_ok=True)
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        rect = json.loads(pg.ev(RECT_JS))

        # 先记 idle 基线（角色正常时的该区域）
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
        time.sleep(2.0)
        p0 = os.path.join(outdir, 'idle.png')
        pg.shot(p0)
        s_idle = region_stats(p0, rect, rel)
        print('idle 基线    mean=%s std=%s' % (s_idle['mean'], s_idle['std']))

        # 播触发动作
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
        time.sleep(a.wait)
        p1 = os.path.join(outdir, 'clip.png')
        pg.shot(p1)
        s_clip = region_stats(p1, rect, rel)
        print('播 %-12s mean=%s std=%s' % (a.clip, s_clip['mean'], s_clip['std']))

        # 该动作下的几何
        first = cands[0] if cands else -1
        if first >= 0:
            g = pg.ev(GEOM % (first, first, first))
            print('候选 %d 几何: %s' % (first, g))

        print()
        print('--- 逐个压制（每次重新播该动作，保证同一起点）---')
        results = []
        for i in list(cands) + [-1]:
            tag = 'neg(none)' if i < 0 else str(i)
            # 重播
            pg.ev(CLEAR)
            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play('idle'));}catch(e){return 'e'}})()")
            time.sleep(0.8)
            if i >= 0:
                pg.ev(INSTALL % ('[%d]' % i))
            else:
                # 阴性：压制一个确定无关的小件（找最小的可见件）
                mini = pg.ev(r"""(function(){try{
                  const cm=window.__l2ModelRef().internalModel.coreModel; const n=cm.getDrawableCount();
                  var best=-1,ba=0;
                  for(var k=0;k<n;k++){ var v=null; try{v=cm.getDrawableVertexPositions(k);}catch(e){}
                    if(!v||v.length<8) continue;
                    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
                    for(var q=0;q<v.length;q+=2){const x=v[q],y=v[q+1];
                      if(!isFinite(x)||!isFinite(y))continue;
                      if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;}
                    const ar=(x1-x0)*(y1-y0);
                    let vis=false,op=0;
                    try{vis=!!cm.getDrawableDynamicFlagIsVisible(k);}catch(e){}
                    try{op=cm.getDrawableOpacity(k);}catch(e){}
                    if(vis&&op>0.05&&ar>0&&(best<0||ar<ba)){best=k;ba=ar;}
                  }
                  return String(best);
                }catch(e){return '-1'}})()""")
                try:
                    mi = int(mini)
                except Exception:
                    mi = -1
                if mi >= 0:
                    pg.ev(INSTALL % ('[%d]' % mi))
                    tag = 'neg(%d)' % mi

            pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
            time.sleep(a.wait)
            pp = os.path.join(outdir, 'sup_%s.png' % tag.replace('(', '_').replace(')', ''))
            pg.shot(pp)
            s = region_stats(pp, rect, rel)
            # 与「不压制」的 clip 比
            dl = max(abs(s['mean'][k] - s_clip['mean'][k]) for k in range(3))
            dv = abs(s['std'] - s_clip['std'])
            results.append((tag, dl, dv, s))
            print('  压 %-10s mean=%s std=%-6s  vs不压制: 色差=%-6.1f 方差差=%.1f' % (
                tag, s['mean'], s['std'], dl, dv))
            pg.ev(CLEAR)

        print()
        print('--- 结论（灰块是噪点 ⇒ std 高；消失 ⇒ std 骤降且均值变暗/变亮）---')
        base_std = s_clip['std']
        hits = [(t, dl, dv) for t, dl, dv, _ in results if not t.startswith('neg') and dv >= 3.0 and dl >= 8]
        negs = [(t, dl, dv) for t, dl, dv, _ in results if t.startswith('neg')]
        if hits:
            for t, dl, dv in sorted(hits, key=lambda x: -x[2]):
                print('   ✅ 压 %s ⇒ 方差不均 %+.1f、色差 %.1f ⇒ 它就是灰块' % (t, dv, dl) if False else
                      '   ✅ 压 %-8s ⇒ 方差变化 %+.1f、色差 %.1f ⇒ 它是灰块来源' % (t, -dv if base_std > 0 else dv, dl))
        for t, dl, dv in negs:
            print('   阴性 %-10s 方差变化 %.1f 色差 %.1f  %s' % (
                t, dv, dl, '（未变，✅ 判据可区分）' if dv < 3 else '（也变了，⚠️ 无区分力）'))
        return 0
    finally:
        try:
            pg.ev(CLEAR)
        except Exception:
            pass
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
