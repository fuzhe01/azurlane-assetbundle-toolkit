# -*- coding: utf-8 -*-
"""probe_ghost_rect_sweep.py — 逐档扫 `touch_drag28`，用**画面分割/矩形度量**找出「缩小版角色矩形」的档位。

## 与 2026-11-18 那轮的根本区别（判据换了）
```
旧判据：量 ArtMesh26(idx845) 的屏幕坐标  → 已被 g19 文档否证（它恒 op=0/vis=0，三档位移 0）
新判据：量**合成后的画面**——网格分块色、规整矩形连通块、边缘集中度
       不看任何 drawable 的坐标，因此不受「某个件不画」影响
```
`ghost_rect_metrics` 里三条度量互相独立：
```
grid        3×3 各格平均色/亮度/覆盖率   ⇒ 某格突然像「另一个缩小的人」时，该格色/亮度会与邻格分家
rects       规整矩形连通块（填充率 ≥0.7、长宽比 0.2~5）⇒ 直接命中「矩形块」这个形态
edges       最强 3 列/行吃掉多少边缘能量 ⇒ 笔直四边形边界 vs 自然画面
```

## 为什么要扫参数值而不是播动作
`touch_drag28` 是**拖动型**参数（`COSTUME_DRAG` 行，parts=[-30,0,30]），
它不对应独立动作组；游戏里由玩家拖分屏线写入。逐档写值等价于「把线拖到各处」，
覆盖了全部可达状态，比播那一个动作更彻底。

## 写入方式（关键，不能绕过产品层）
`core.setParameterValueById` 会被页面每帧 `paramExec` 覆写 ⇒ 假阴性。
必须写 `window.__l2DragTarget[param]`，由页面自己的每帧消费逻辑以 P_REL 写入
（`gallery_src/index.html` 的 `_dt3` 遍历段）。这也是 ougen_8 那批探针验证过的路径。

## 用法
```
py -3 scripts/diag/probe_ghost_rect_sweep.py
py -3 scripts/diag/probe_ghost_rect_sweep.py --ship feiteliekaer_4 --param touch_drag28 --steps 11
py -3 scripts/diag/probe_ghost_rect_sweep.py --play touch_drag28   # 改为播动作组逐帧
```
输出：`.diag/ghost_rect/sweep.json` + 每档 PNG；终端只打印紧凑表格。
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
import ghost_rect_metrics as GM  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')


def wait_model(pg, timeout=70):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(1.0)
        if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.0)
            return True
    return False


def param_range(pg, name):
    js = ("(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;"
          "var i=c.getParameterIndex(%s);"
          "if(i<0) return 'null';"
          "return JSON.stringify({i:i,min:c.getParameterMinimumValue(i),max:c.getParameterMaximumValue(i),"
          "def:c.getParameterDefaultValue(i),cur:c.getParameterValueByIndex(i)})}catch(e){return 'ERR '+e}})()"
          % json.dumps(name))
    s = pg.ev(js)
    if not s or s == 'null' or str(s).startswith('ERR'):
        return None
    return json.loads(s)


def set_param(pg, name, v):
    pg.ev("(function(){window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
          "window.__l2DragTarget[%s]=%r;return 1})()" % (json.dumps(name), float(v)))


def read_param(pg, name):
    s = pg.ev("(function(){try{return String(window.__l2ModelRef().internalModel.coreModel"
              ".getParameterValueById(%s))}catch(e){return 'ERR'}})()" % json.dumps(name))
    try:
        return float(s)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--param', default='touch_drag28')
    ap.add_argument('--steps', type=int, default=11)
    ap.add_argument('--idle', default='idle')
    ap.add_argument('--play', default=None, help='改为播这个动作组并逐帧截图')
    ap.add_argument('--frames', type=int, default=24, help='--play 模式下取几帧')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    out = a.out or os.path.join(ROOT, '.diag', 'ghost_rect')
    os.makedirs(out, exist_ok=True)
    url = '%s/index.html?ship=%s' % (BASE, a.ship)

    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='gsweep')
    rec = {'ship': a.ship, 'param': a.param, 'mode': 'param' if not a.play else 'play',
           'frames': [], 'url': url}
    try:
        if not wait_model(pg):
            print('!! 模型未就绪（__l2ShipParamOk 不是 true）')
            return
        pg.ev("window.__l2SplitSnap=0")
        print('__l2SplitSnap 读回 =', pg.ev("String(window.__l2SplitSnap)"))

        if a.play:
            # ── 模式 B：播动作逐帧 ──
            pg.ev("(typeof window.__l2play==='function')?(window.__l2play(%s),'ok'):'no'" % json.dumps(a.play))
            time.sleep(0.6)
            for k in range(a.frames):
                p = os.path.join(out, 'play_%02d.png' % k)
                pg.shot(p)
                m = GM.summarize(p)
                m['k'] = k
                rec['frames'].append(m)
                time.sleep(0.20)
                print('  frame %2d  edges(col=%.3f row=%.3f) rects=%d'
                      % (k, m['edges']['col_peak_frac'], m['edges']['row_peak_frac'], len(m['rects'])))
        else:
            pr = param_range(pg, a.param)
            if not pr:
                print('!! 参数 %s 不在本模型参数表内（getParameterIndex<0）' % a.param)
                return
            print('参数:', json.dumps(pr, ensure_ascii=False))
            rec['paramInfo'] = pr
            lo, hi = pr['min'], pr['max']
            n = max(2, a.steps)
            vals = [lo + (hi - lo) * i / float(n - 1) for i in range(n)]
            for k, v in enumerate(vals):
                set_param(pg, a.param, v)
                time.sleep(1.0)
                rb = read_param(pg, a.param)
                p = os.path.join(out, 'v%02d_%+.2f.png' % (k, v))
                pg.shot(p)
                m = GM.summarize(p)
                m['k'] = k
                m['set'] = round(v, 3)
                m['readback'] = rb
                rec['frames'].append(m)
                r0 = m['rects'][0] if m['rects'] else None
                print('  v=%+7.2f rb=%-8s edges(col=%.3f row=%.3f) rects=%d %s'
                      % (v, rb, m['edges']['col_peak_frac'], m['edges']['row_peak_frac'],
                         len(m['rects']),
                         ('top:%.3f@%s' % (r0['area_frac'], r0['bbox_frac'])) if r0 else ''))
            try:
                pg.ev("(function(){try{delete window.__l2DragTarget[%s]}catch(e){};return 1})()"
                      % json.dumps(a.param))
            except Exception:
                pass

        jf = os.path.join(out, 'sweep.json')
        with open(jf, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        print('saved:', jf)

        # 排名：按「最强矩形块」的面积×填充率×边缘集中度
        def score(m):
            r = m['rects'][0] if m['rects'] else {'area_frac': 0, 'fill': 0}
            return r['area_frac'] * r['fill'] * (1 + m['edges']['col_peak_frac'])
        rank = sorted(rec['frames'], key=score, reverse=True)[:3]
        print('\nTOP3 疑似档位:')
        for m in rank:
            print('  k=%s v=%s score=%.3f rects=%s' % (m.get('k'), m.get('set'),
                                                       score(m), json.dumps(m['rects'][:2], ensure_ascii=False)))
    finally:
        pg.close()


if __name__ == '__main__':
    main()
