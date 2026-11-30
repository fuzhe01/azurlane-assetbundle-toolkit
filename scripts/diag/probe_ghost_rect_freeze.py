# -*- coding: utf-8 -*-
"""probe_ghost_rect_freeze.py — 冻结 + 手动步进，逐帧扫动作/参数，找「画面里出现规整矩形」的那一帧。

## 相对上一版（probe_ghost_rect_scan.py）的三处硬修正
```
1  **冻结**：不冻结时同一状态连拍两帧都有 4~12% 差异（呼吸/物理/待机动画在动），
   任何「压一次测一次」的判据都会被动画变化污染。
   判据前置：冻结后连拍两帧差值必须 ≈0（实测可做到 0.0%）。
2  **步进**：冻结态下用 `PIXI.Ticker.shared.update(t)` 手动推进，
   每次推进固定 33.3ms ⇒ 帧与帧之间只有动画相位差，没有 wall-clock 抖动。
3  **JPEG**：1049×779 PNG ≈370 KB / JPEG(q85) ≈40 KB。PNG 连续 30+ 张必被浏览器掐断
   （实测 `ConnectionResetError 10054`），JPEG 把传输量降一个数量级。
```

## 判据（已通过阳性/阴性自检，见 selftest_ghost_rect_metrics.py 5/5）
```
rect_candidates  由最强 2 竖峰 + 2 横峰围出候选框（规整矩形 = 边界笔直，这是定义性特征）
                 附加约束：面积 2%~85%、长宽比 0.2~5、框内外亮度差 ≥8
```

## 用法
```
py -3 scripts/diag/probe_ghost_rect_freeze.py --groups touch_drag --frames 4
py -3 scripts/diag/probe_ghost_rect_freeze.py --param touch_drag28 --steps 9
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

import ghost_lab as GL  # noqa: E402
import ghost_rect_metrics as GM  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'freeze')


def list_groups(pg):
    s = pg.ev(r"""(function(){try{
      var im=window.__l2ModelRef().internalModel;
      var defs=im.motionManager.definitions||{}, o=[];
      for(var g in defs){ if((defs[g]||[]).length>0) o.push(g); }
      return JSON.stringify(o);}catch(e){return 'ERR '+e}})()""")
    try:
        return json.loads(s)
    except Exception:
        return []


def measure(path):
    r = GM.rect_candidates(path)
    e = GM.edges(path)
    return {'nrect': len(r), 'rect': r[0] if r else None,
            'col': e['col_peak_frac'], 'row': e['row_peak_frac']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--param', default=None, help='改用参数逐档模式')
    ap.add_argument('--groups', default='', help='动作组前缀，逗号分隔；空=全部')
    ap.add_argument('--skip', default='', help='跳过已扫过的组（断点续扫）')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--frames', type=int, default=4)
    ap.add_argument('--steps', type=int, default=9)
    ap.add_argument('--frame_ms', type=float, default=33.3)
    ap.add_argument('--scale', type=float, default=0.35)
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship(a.ship, tag='gfz')
    rec = {'ship': a.ship, 'mode': 'param' if a.param else 'groups', 'rows': [],
           'reconnects': 0}
    clip = None
    groups = []
    try:
        clip = GL.canvas_clip(pg, scale=a.scale)
        rec['clip'] = clip

        print('freeze:', GL.freeze(pg))
        ok_fz, pct = GL.freeze_ok(pg, clip, OUT)
        print('冻结判据: ok=%s 连拍两帧差异=%s%%' % (ok_fz, pct))
        if not ok_fz:
            print('!! 冻结未生效 ⇒ 逐帧判据不可用，终止')
            return

        shot = os.path.join(OUT, '_f.jpg')

        def reconnect():
            """重开页面并重新冻结。实测连续 40 张左右截图后 CDP ws 必被重置。"""
            nonlocal pg, clip
            print('     !! CDP 连接重置，重开页面继续')
            try:
                pg.close()
            except Exception:
                pass
            pg = GL.open_ship(a.ship, tag='gfz_r')
            clip = GL.canvas_clip(pg, scale=a.scale)
            rec['clip'] = clip
            GL.freeze(pg)
            rec['reconnects'] += 1

        def thaw_and_back():
            """重连后动作要重播，由调用方处理。"""
            pass

        if a.param:
            pi = GL.param_info(pg, a.param)
            if not pi:
                print('!! 参数不存在:', a.param)
                return
            rec['paramInfo'] = pi
            vals = [pi['min'] + (pi['max'] - pi['min']) * i / float(a.steps - 1)
                    for i in range(a.steps)]
            for k, v in enumerate(vals):
                try:
                    GL.set_param(pg, a.param, v)
                    GL.step(pg, a.frame_ms)
                    time.sleep(0.12)
                    GL.step(pg, a.frame_ms)
                    GL.shot_clip(pg, shot, clip, jpeg=85)
                except Exception:
                    reconnect()
                    GL.set_param(pg, a.param, v)
                    GL.step(pg, a.frame_ms)
                    time.sleep(0.12)
                    GL.shot_clip(pg, shot, clip, jpeg=85)
                m = measure(shot)
                m['k'] = k
                m['set'] = round(v, 2)
                rec['rows'].append(m)
                print('  v=%+7.2f nrect=%d col=%.3f row=%.3f %s'
                      % (v, m['nrect'], m['col'], m['row'],
                         ('area=%.3f bbox=%s lum=%s' % (m['rect']['area_frac'],
                                                        m['rect']['bbox_frac'],
                                                        m['rect']['lum_delta'])) if m['rect'] else ''))
        else:
            groups = list_groups(pg)
            if a.groups:
                pref = tuple(x.strip() for x in a.groups.split(',') if x.strip())
                groups = [g for g in groups if g.startswith(pref)]
            if a.skip:
                done = set(x.strip() for x in a.skip.split(',') if x.strip())
                groups = [g for g in groups if g not in done]
            if a.limit:
                groups = groups[:a.limit]
            print('扫 %d 个组 × %d 帧（冻结+步进）' % (len(groups), a.frames))
            for gi, g in enumerate(groups):
                row = {'group': g, 'frames': []}

                def play():
                    pg.ev("(function(){try{return String(window.__l2play(%s))}"
                          "catch(e){return 'ERR'}})()" % json.dumps(g))

                try:
                    play()
                    for k in range(a.frames):
                        GL.step(pg, a.frame_ms)
                        time.sleep(0.10)
                        GL.shot_clip(pg, shot, clip, jpeg=85)
                        m = measure(shot)
                        m['k'] = k
                        row['frames'].append(m)
                except Exception:
                    reconnect()
                    try:
                        play()
                        for k in range(a.frames):
                            GL.step(pg, a.frame_ms)
                            time.sleep(0.10)
                            GL.shot_clip(pg, shot, clip, jpeg=85)
                            mm = measure(shot)
                            mm['k'] = k
                            row['frames'].append(mm)
                    except Exception as ex2:
                        print('  !! 重连后仍失败: %s' % type(ex2).__name__)
                        row['error'] = str(ex2)[:120]

                hit = [f for f in row['frames'] if f['nrect'] > 0]
                row['nhit'] = len(hit)
                rec['rows'].append(row)
                if hit:
                    best = max(hit, key=lambda f: f['rect']['area_frac'])
                    print('  [%3d/%3d] %-18s 命中 %d/%d  area=%.3f bbox=%s'
                          % (gi + 1, len(groups), g, len(hit), a.frames,
                             best['rect']['area_frac'], best['rect']['bbox_frac']))
                    # 命中即留一张原尺寸 PNG 存档
                    try:
                        png = os.path.join(OUT, '%s__f%02d.png' % (g, best['k']))
                        GL.shot_clip(pg, png, GL.canvas_clip(pg, scale=1.0))
                    except Exception:
                        pass
                else:
                    print('  [%3d/%3d] %-18s 命中 0/%d'
                          % (gi + 1, len(groups), g, a.frames))
                # 增量落盘：断线也不丢已扫的
                if gi % 10 == 0:
                    with open(os.path.join(OUT, 'freeze.partial.json'), 'w', encoding='utf-8') as f:
                        json.dump(rec, f, ensure_ascii=False, indent=1)

        jf = os.path.join(OUT, 'freeze.json')
        with open(jf, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        print('saved: %s  reconnects=%d' % (jf, rec['reconnects']))

        def sc(m):
            return m['rect']['area_frac'] if m['rect'] else 0.0
        flat = []
        for r in rec['rows']:
            if 'frames' in r:
                for fm in r['frames']:
                    flat.append((r['group'], fm))
            else:
                flat.append((a.param, r))
        flat.sort(key=lambda t: -sc(t[1]))
        print('\nTOP5（按矩形面积占比）:')
        for g, m in flat[:5]:
            print('   %-18s k=%-2s score=%.4f %s'
                  % (g, m['k'], sc(m),
                     json.dumps(m['rect'], ensure_ascii=False)[:180] if m['rect'] else '-'))
    finally:
        try:
            GL.thaw(pg)
        except Exception:
            pass
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    main()
