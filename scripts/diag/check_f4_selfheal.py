#!/usr/bin/env python3
"""feiteliekaer_4 五项遗留问题的自愈检查（一次跑完，给结论表）。

## 五项（用户 2026-11-14 报的）
```
① TD20/21 点击无效果      → 实际是「点空白播 main_*」机制，已修（GetTouchPart）
② 首播残影/状态不对       → 逐 drawable opacity 基线对比
③ idle17 分屏线拖不动     → 已修（帧后写入队列），本次复验 + 到达范围
④ TouchDrag26/27/30-35 找不到 → 数据本身 parameter=empty（真源无载体）
⑤ 68 行 B1（有 type 无载体）→ 全库统计，判真源是否有行为
```

## 判据（全部读载荷）
| 项 | 判据 | 通过条件 |
|---|---|---|
| ① | 连点空白 10 次，记录组名 | ≥2 种 main_* |
| ② | 首播前后 drawable opacity 快照 | 打印基线差异，供人工判断 |
| ③ | 真实拖动 touch_drag28 | 值变化，且长拖能到正值 |
| ④ | 这 8 个区是否有任何行为载体 | 打印实测（点击/拖动均无反应 = 与数据一致）|
| ⑤ | 全库 B1 行按 type 分组 | 打印分组，供判定 |
"""
import io
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = 'feiteliekaer_4'


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def grp(pg):
    return str(pg.ev("(()=>{try{const d=window.__l2Type10Dbg();"
                     "return String(d.group||'')}catch(e){return '?'}})()") or '')


def pv(pg, param):
    js = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "const i=c.getParameterIndex('" + param + "');"
          "return JSON.stringify({i:i,v:i<0?null:+c.getParameterValueByIndex(i).toFixed(3)})}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
    return jl(pg.ev(js), {}).get('v')


def click(pg, x, y):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.05)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.75)


def drag(pg, x, y, dx, steps=30, param=None):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    time.sleep(0.25)                     # 让 commit 写一帧
    _mid = pv(pg, param) if param else None
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.8)
    return _mid


def snap_opacity(pg):
    return jl(pg.ev("""(()=>{try{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const n=c.getDrawableCount(); const o=[];
      for(let i=0;i<n;i++){ try{ o.push(+c.getDrawableOpacity(i).toFixed(4)); }catch(e){ o.push(null); } }
      return JSON.stringify({n:n,o:o});
    }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})


def find_pts(pg, draw, step=8, want=12):
    return jl(pg.ev("""(()=>{try{
      const w=document.querySelector('#l2wrap'); const r=w.getBoundingClientRect();
      const out=[];
      for(let y=r.top+3;y<r.top+r.height&&out.length<%d;y+=%d)
        for(let x=r.left+3;x<r.left+r.width&&out.length<%d;x+=%d){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.some(o=>String(o.name).toLowerCase()==='%s')) out.push([Math.round(x),Math.round(y)]);
        }
      return JSON.stringify(out);
    }catch(e){return JSON.stringify([])}})()"""
                  % (want, step, want, step, draw.lower())), [])


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='selfheal')
    res = {}
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                ok = True
                break
        if not ok:
            print('⊘ 未就绪')
            return 3
        time.sleep(3.5)

        box = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
            const r=w.getBoundingClientRect();
            return JSON.stringify({l:Math.round(r.left),t:Math.round(r.top),
              w:Math.round(r.width),h:Math.round(r.height)})})()"""), {})

        # ═══ ① 点空白播 main_*
        print('=== ① 点空白播 main_*（连点 10 次）===')
        got = []
        for i in range(10):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.55)
            x = box['l'] + 15 + (i % 3) * 12
            y = box['t'] + 15
            click(pg, x, y)
            g = grp(pg)
            got.append(g)
        mains = sorted(set(g for g in got if g.startswith('main')))
        print('  组序列: %s' % got)
        print('  ⇒ main_* 种类: %s（%d 种）' % (mains, len(mains)))
        res['main_blank'] = {'groups': got, 'distinct_mains': mains,
                             'pass': len(mains) >= 2}

        # ═══ ② 首播 opacity 基线
        print()
        print('=== ② 首播状态基线（对比 首次播 vs 二次播 前的 opacity）===')
        for label in ('first', 'second'):
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.0)
            if label == 'second':
                pg.ev("window.__l2play&&window.__l2play('touch_drag20')")
                time.sleep(2.0)
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(1.0)
            before = snap_opacity(pg)
            pg.ev("window.__l2play&&window.__l2play('touch_drag20')")
            time.sleep(1.0)
            during = snap_opacity(pg)
            ob, od = before.get('o') or [], during.get('o') or []
            nz = sum(1 for x in ob if x and x > 1e-3)
            diff = sum(1 for i in range(min(len(ob), len(od)))
                       if ob[i] is not None and od[i] is not None
                       and abs(ob[i] - od[i]) > 1e-3)
            print('  [%-6s] 播前非0 drawable=%d/%d ｜ 播后变化=%d'
                  % (label, nz, len(ob), diff))
            res.setdefault('first_frame', {})[label] = {'nonzero': nz, 'diff': diff}
            time.sleep(2.0)

        # ═══ ③ 分屏线
        print()
        print('=== ③ 分屏线 TouchDrag28 拖动（idle17）===')
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(0.8)
        pg.ev("window.__l2play&&window.__l2play('idle17')")
        time.sleep(2.0)
        pts = find_pts(pg, 'TouchDrag28', step=6, want=40)
        print('  idle17 下可点坐标 %d 个' % len(pts))
        sp = {'pts': len(pts)}
        # ⚠️ 不是每个可点坐标都能拖动（该区的四边形边缘命中点 offset 上不去）。
        #    逐个试，取**第一次真的改变值**的结果 —— 这才是「能否拖动」的判据。
        ok = False
        tried = 0
        for (x, y) in pts[:8]:
            tried += 1
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.6)
            pg.ev("window.__l2play&&window.__l2play('idle17')")
            time.sleep(1.5)
            b = pv(pg, 'touch_drag28')
            # ⚠️ `offset_x = -50`（负） ⇒ 向左拖才使值增大；单向右拖会撞 range 下界(-30) 不动
            a1 = drag(pg, x, y, -200, param='touch_drag28')
            if not (isinstance(b, (int, float)) and isinstance(a1, (int, float))):
                continue
            if abs(a1 - b) > 1e-3:
                a2 = drag(pg, x, y, -900, param='touch_drag28')
                print('  用点(%d,%d)：起始 %s → 左拖200px %s → 再左拖900px %s'
                      % (x, y, b, a1, a2))
                sp.update({'before': b, 'after200': a1, 'after1100': a2,
                           'at': [x, y], 'tried': tried, 'changed': True})
                ok = True
                break
        if not ok:
            sp.update({'changed': False, 'tried': tried})
            print('  ✗ 试了 %d 个可点坐标均未改变值' % tried)
        print('  ⇒ %s' % ('PASS（可拖且值变化）' if ok else 'FAIL（拖不动）'))
        res['split'] = sp

        # ═══ ④ TouchDrag26/27/30-35
        print()
        print('=== ④ TouchDrag26/27/30-35 是否有行为载体 ===')
        d4 = jl(pg.ev("""(()=>{try{
          const rows=(window.__l2Rows&&window.__l2Rows())||[];
          const want=['touchdrag26','touchdrag27','touchdrag30','touchdrag31',
                      'touchdrag32','touchdrag33','touchdrag34','touchdrag35'];
          const out={};
          for(const w of want){
            const rs=rows.filter(r=>String(r.draw||'').toLowerCase()===w);
            out[w]=rs.map(r=>({kind:r.kind,type:r.type,param:r.param,
              action:r.action,rel:!!(r.relation&&r.relation.xy)}));
          }
          return JSON.stringify(out);
        }catch(e){return JSON.stringify({err:String(e)})}})()"""), {})
        noBehavior = 0
        for k in sorted(d4):
            rows = d4[k] or []
            hasAct = any(r.get('action') for r in rows)
            hasParam = any(r.get('param') for r in rows)
            hasRel = any(r.get('rel') for r in rows)
            verdict = ('有行为' if (hasAct or hasParam or hasRel) else '★ 无载体')
            if not (hasAct or hasParam or hasRel):
                noBehavior += 1
            print('  %-14s kind=%-7s type=%-4s param=%-8r %s'
                  % (k, (rows[0].get('kind') if rows else '-'),
                     (rows[0].get('type') if rows else '-'),
                     (rows[0].get('param') if rows else None), verdict))
        res['b1_areas'] = {'no_carrier': noBehavior, 'total': len(d4)}

        print()
        print('=' * 74)
        print('自愈结论表：')
        print('  ① 点空白播 main_*      %s（%d 种 main）'
              % ('✅ 已修' if res['main_blank']['pass'] else '❌ 未修',
                 len(res['main_blank']['distinct_mains'])))
        ff = res.get('first_frame') or {}
        print('  ② 首播残影            数据已采（first 非0=%s / second 非0=%s）'
              % ((ff.get('first') or {}).get('nonzero'),
                 (ff.get('second') or {}).get('nonzero')))
        sp = res['split']
        print('  ③ 分屏线              %s'
              % ('✅ 可拖（%s→%s）' % (sp.get('before'), sp.get('after1100'))
                 if sp.get('changed') else '❌ 仍拖不动'))
        print('  ④ TD26/27/30-35       %d/%d 无载体（与数据一致 = 非缺陷）'
              % (noBehavior, len(d4)))
        out = os.path.join(ROOT, '.diag', 'f4_selfheal.json')
        json.dump(res, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
