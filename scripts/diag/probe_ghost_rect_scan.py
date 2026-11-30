# -*- coding: utf-8 -*-
"""probe_ghost_rect_scan.py — 逐个动作播放并逐帧裁画布度量，找出「画面里出现规整矩形」的动作/帧。

## 判据来源（先说清楚为什么用这套）
1. `touch_drag28` 逐档写值与逐帧播放实测：**7 档画面几乎完全不变**
   （col 0.039~0.042 / row 0.261~0.264 / 亮度极差 113~117 恒定），
   播 24 帧同样不变 ⇒ 该参数在当前页面状态下不驱动可见画面，
   「部分动作出现矩形」不可能靠它找到。必须直接扫动作组。
2. `ghost_rect_metrics.rect_candidates` 已通过阳性/阴性自检（5/5）：
   合成矩形（亮/暗/半透明）全被检出、纯渐变与真实干净帧全不误报。
   ⇒ 本轮 `rects` 读数可信（上一轮同形读数不可信，旧实现在阳性样本上就是 0）。

## 每帧记录
```
rects      规整矩形候选（含 bbox_frac / area_frac / lum_delta / 峰位置）
edges      col_peak_frac / row_peak_frac
grid3      3×3 各格亮度与覆盖率
```
不做「与基线比差异」的那种判据 —— 2026-11-18 已证它把 16/26 动作报异常，无区分力。

## 用法
```
py -3 scripts/diag/probe_ghost_rect_scan.py --limit 5                 # 先小批验证仪器
py -3 scripts/diag/probe_ghost_rect_scan.py --groups idle,touch_drag   # 按前缀筛
py -3 scripts/diag/probe_ghost_rect_scan.py --frames 6 --settle 0.35
```
输出：`.diag/ghost_rect/scan/scan.json` + 命中帧的 PNG（只存命中帧，省磁盘）。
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

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'scan')


def list_groups(pg):
    s = pg.ev(r"""(function(){try{
      var im=window.__l2ModelRef().internalModel;
      var defs=im.motionManager.definitions||{};
      var o=[]; for(var g in defs){ if((defs[g]||[]).length>0) o.push(g); }
      return JSON.stringify(o);
    }catch(e){return 'ERR '+e}})()""")
    try:
        return json.loads(s)
    except Exception:
        print('!! 取动作组失败:', s)
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--groups', default='', help='逗号分隔的前缀，空=全部')
    ap.add_argument('--limit', type=int, default=0, help='最多扫几个组（0=全部）')
    ap.add_argument('--frames', type=int, default=5)
    ap.add_argument('--settle', type=float, default=0.30)
    ap.add_argument('--keep', action='store_true', help='命中帧保留 PNG')
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship(a.ship, tag='gscan')
    rec = {'ship': a.ship, 'hits': [], 'all': [], 'reconnects': 0}
    try:
        clip = GL.canvas_clip(pg)
        rec['clip'] = clip
        groups = list_groups(pg)
        print('动作组 %d 个' % len(groups))
        if a.groups:
            pref = tuple(x.strip() for x in a.groups.split(',') if x.strip())
            groups = [g for g in groups if g.startswith(pref)]
            print('按前缀过滤后 %d 个: %s' % (len(groups), ','.join(groups[:40])))
        if a.limit:
            groups = groups[:a.limit]
        print('本次扫 %d 个组 × %d 帧' % (len(groups), a.frames))

        for gi, g in enumerate(groups):
            # 连接被重置过就重开页面（实测长时间逐帧截图会被浏览器掐断 ws，
            # 这是客户端连接问题、不是产品行为 ⇒ 必须能自愈，否则中途整轮作废）
            try:
                r = pg.ev("(function(){try{ var ok=window.__l2play(%s); return String(ok); }"
                          "catch(e){ return 'ERR '+e }})()" % json.dumps(g))
            except Exception as ex:
                print('  !! 连接异常（%s），重开页面后继续' % type(ex).__name__)
                try:
                    pg.close()
                except Exception:
                    pass
                pg = GL.open_ship(a.ship, tag='gscan2')
                clip = GL.canvas_clip(pg)
                rec['clip'] = clip
                rec['reconnects'] += 1
                r = pg.ev("(function(){try{ var ok=window.__l2play(%s); return String(ok); }"
                          "catch(e){ return 'ERR '+e }})()" % json.dumps(g))
            time.sleep(0.45)
            row = {'group': g, 'playok': r, 'frames': []}
            for k in range(a.frames):
                p = os.path.join(OUT, '_tmp.png')
                try:
                    GL.shot_clip(pg, p, clip)
                except Exception as ex:
                    print('  !! 截图连接异常（%s），重开页面' % type(ex).__name__)
                    try:
                        pg.close()
                    except Exception:
                        pass
                    pg = GL.open_ship(a.ship, tag='gscan3')
                    clip = GL.canvas_clip(pg)
                    rec['clip'] = clip
                    rec['reconnects'] += 1
                    pg.ev("(function(){try{ return String(window.__l2play(%s)) }"
                          "catch(e){ return 'ERR '+e }})()" % json.dumps(g))
                    time.sleep(0.6)
                    GL.shot_clip(pg, p, clip)
                m = GM.summarize(p)
                f = {'k': k,
                     'nrect': len(m['rects']),
                     'top': m['rects'][0] if m['rects'] else None,
                     'edge_col': m['edges']['col_peak_frac'],
                     'edge_row': m['edges']['row_peak_frac']}
                row['frames'].append(f)
                if m['rects'] and a.keep:
                    keep = os.path.join(OUT, '%s__f%02d.png' % (g, k))
                    try:
                        os.replace(p, keep)
                    except Exception:
                        pass
                time.sleep(a.settle)
            hit = [f for f in row['frames'] if f['nrect'] > 0]
            row['nhit'] = len(hit)
            if hit:
                rec['hits'].append({'group': g, 'frames': hit})
            rec['all'].append(row)
            print('  [%2d/%2d] %-18s playok=%-6s 命中 %d/%d%s'
                  % (gi + 1, len(groups), g, str(r)[:6], len(hit), a.frames,
                     ('  first=%s area=%.3f lum_d=%s' % (hit[0]['top']['bbox_frac'],
                                                         hit[0]['top']['area_frac'],
                                                         hit[0]['top']['lum_delta'])) if hit else ''))

        jf = os.path.join(OUT, 'scan.json')
        with open(jf, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        print('\nsaved: %s  (reconnects=%d)' % (jf, rec['reconnects']))
        print('命中组 %d / %d' % (len(rec['hits']), len(rec['all'])))
        for h in rec['hits'][:12]:
            print('   %-18s frames=%s' % (h['group'], [f['k'] for f in h['frames']]))
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    main()
