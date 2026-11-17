"""find_ghost_drawables.py — 找出「某个动作打开了一件本该不显示的大块半透明件」。

## 为什么换判据（2026-11-18，第一次尝试失败）
`sweep_ghost_motions.py` 用「与 idle 的画面差」找异常动作 ⇒ **26 个动作里 16 个超阈值**，
因为动作本来就该改变画面 ⇒ 判据没有区分力（违反 §40「改一个自变量就翻转」）。

## 新判据（三重筛选，缺一不可）
```
G1  该 drawable 在 idle 下 vis=false 或 op<0.02      （本来不该被看到）
G2  在该动作下 vis=true 且 0.05 <= op <= 0.95        （被打开且半透明）
G3  面积占画布 >= 12%                                 （"大块"，不是细节件）
⇒ 三条同时成立 = 该动作凭空打开了一块大面积的半透明件 = 残影候选
```
阴性对照：同一批动作里**没有**满足三条的，必须报 0（否则判据在瞎报）。

## 用法
```
py -3 scripts/diag/find_ghost_drawables.py --ship feiteliekaer_4
py -3 scripts/diag/find_ghost_drawables.py --ship feiteliekaer_4 --only touch_drag
```
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：判据「动作打开大件」把 26 个动作里的 25 个都报出来 ⇒ 没有区分力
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

# 逐 drawable 快照：只要「面积占比 / opacity / 可见 / blend / 名字」
DUMP = r"""(()=>{try{
  const im=window.__l2ModelRef().internalModel;
  const cm=im.coreModel;
  const n=cm.getDrawableCount();
  let cw=0,ch=0;
  try{ cw=cm.getCanvasWidth?cm.getCanvasWidth():0; ch=cm.getCanvasHeight?cm.getCanvasHeight():0; }catch(e){}
  const out=[];
  let ux0=1e9,uy0=1e9,ux1=-1e9,uy1=-1e9;
  for(let i=0;i<n;i++){
    let v=null; try{ v=cm.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<8) continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k<v.length;k+=2){
      const x=v[k],y=v[k+1];
      if(!isFinite(x)||!isFinite(y)) continue;
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;
    }
    if(!(x1>x0&&y1>y0)) continue;
    if(x0<ux0)ux0=x0; if(x1>ux1)ux1=x1; if(y0<uy0)uy0=y0; if(y1>uy1)uy1=y1;
    let op=0,vis=false,blend=0;
    try{ op=cm.getDrawableOpacity(i); }catch(e){}
    try{ vis=!!cm.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ blend=cm.getDrawableBlendMode(i); }catch(e){}
    out.push([i,+(x1-x0).toFixed(2),+(y1-y0).toFixed(2),+op.toFixed(4),vis?1:0,blend]);
  }
  if(!(cw>0&&ch>0)){ cw=ux1-ux0; ch=uy1-uy0; }
  return JSON.stringify({c:[+cw.toFixed(2),+ch.toFixed(2)],d:out});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def dump(pg):
    try:
        return json.loads(pg.ev(DUMP))
    except Exception:
        return {}


def play(pg, g):
    return pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(g))


def bigs(snap, min_frac=0.12):
    """把快照转成 {idx: (frac, op, vis, blend)}，只留面积够大的"""
    if not snap or 'd' not in snap:
        return {}
    cw, ch = snap['c']
    tot = float(cw) * float(ch)
    if not tot:
        return {}
    out = {}
    for i, w, h, op, vis, blend in snap['d']:
        f = (w * h) / tot
        if f >= min_frac:
            out[i] = dict(frac=round(f, 3), op=op, vis=bool(vis), blend=blend, wh=(w, h))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--only', default=None)
    ap.add_argument('--settle', type=float, default=1.8)
    ap.add_argument('--min-frac', type=float, default=0.12)
    ap.add_argument('--all', action='store_true', help='扫全部动作组（默认只扫带 only 的）')
    a = ap.parse_args()
    ship = a.ship

    m3 = os.path.join(ROOT, 'Output', 'Live2D', ship, ship + '.model3.json')
    j = json.load(open(m3, encoding='utf-8'))
    groups = sorted((j.get('FileReferences', {}).get('Motions') or {}).keys())
    if a.only:
        groups = [g for g in groups if a.only in g]
    print('=== %s：找「动作凭空打开的大块半透明件」（面积>=%.0f%%）===' % (ship, a.min_frac * 100))
    print('扫描 %d 个动作组' % len(groups))

    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + ship, win=(1400, 1000), tag='gd')
    hits = []
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        play(pg, 'idle')
        time.sleep(a.settle + 0.8)
        base = bigs(dump(pg), a.min_frac)
        print('idle 基线：大件 %d 个 → %s' % (
            len(base), {k: (v['op'], v['vis']) for k, v in list(base.items())[:8]}))

        for g in groups:
            play(pg, g)
            time.sleep(a.settle)
            cur = bigs(dump(pg), a.min_frac)
            found = []
            for i, v in cur.items():
                b = base.get(i)
                was_hidden = (b is None) or (not b['vis']) or (b['op'] < 0.02)
                now_visible = v['vis'] and (0.05 <= v['op'] <= 0.95)
                if was_hidden and now_visible:
                    found.append((i, v, b))
            if found:
                hits.append({'group': g, 'items': [{'idx': i, **v} for i, v, _ in found]})
                print('  %-18s <<< 打开 %d 个大件：%s' % (
                    g, len(found),
                    ', '.join('idx%d(%.0f%%,op%.2f,blend%d)' % (i, v['frac'] * 100, v['op'], v['blend'])
                              for i, v, _ in found[:5])))
            else:
                print('  %-18s · 无' % g)

        play(pg, 'idle')
    finally:
        try:
            pg.close()
        except Exception:
            pass

    outp = os.path.join(ROOT, '.diag', 'ghost_drawables_%s.json' % ship)
    json.dump({'ship': ship, 'min_frac': a.min_frac, 'hits': hits},
              open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print()
    print('=== 命中动作组 %d / %d ===' % (len(hits), len(groups)))
    # 统计哪些 drawable 反复出现（= 最可能的常驻残影源）
    from collections import Counter
    c = Counter()
    for h in hits:
        for it in h['items']:
            c[it['idx']] += 1
    print('反复被打开的大件（出现动作数 / 总动作数）：')
    for idx, n in c.most_common(12):
        print('   idx=%-5d 出现 %d 次' % (idx, n))
    print('清单: %s' % outp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
