#!/usr/bin/env python3
"""S975：验「出画（OFF_CANVAS）的判定区在播放动作后会不会进画面」。

## 这个实验要裁决的分母问题
`verify_d2_realclick.py` 把「box 与画布不相交」的区记成 `UNREACHABLE_OFFCANVAS`（出分母）。
依据是 `index.html:5925-5927`（"版本 2 已删"的注释）与 `TROUBLESHOOTING §51` 的说法：
```
「出画的区是**换装按钮的停放位**，动画一开随部件进画面」
```
但这句**从来没有被量化过** —— 只说了"动画一开"，没说什么动作、多少区、进不进来。

## 判据
```
对同一模型：
  ① 静止态读全部区的 canvas box，标记 intersect(画布) 与否
  ② 逐个播 N 个动作，每个动作播到后段再读一次 box
  ③ 统计：有多少「静止态出画」的区，在**至少一个动作下进了画布**
判据 1：change_n > 0          ⇒ 说法成立 ⇒ OFF_CANVAS 不能永久出分母（必须标"当前姿态"）
判据 2：change_n == 0 且 no`  ⇒ 说法在这个模型上不成立
判据 3：对照 —— 静止态**在画布内**的区，播放后不应大面积出画（否则是取数时机问题）
```
**阴/阳样本本身就是这两个判据的组合**：change_n>0 是阳性，change_n==0 是阴性；
两个都必须在**同一判据函数**下判，不许分两套。

用法：
  py -3 scripts/diag/verify_offcanvas_motion.py --model chaijun_6 --motions 3
  py -3 scripts/diag/verify_offcanvas_motion.py --model chaijun_6 --all-motions
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
G = lambda *p: os.path.join(_ROOT, 'Output', 'gallery_v2', *p)

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")

# 一次拿全：每区的 canvas box + 画布半宽/半高（V 空间）
JS_BOXES = r"""(()=>{try{
  const f=window.__L2_HITINFO;
  if(typeof f!=='function') return JSON.stringify({err:'NO_HITINFO'});
  const areas=f();
  let cux=null, cuy=null;
  try{ const m=window.__l2ModelRef&&window.__l2ModelRef();
       const im=m.internalModel, ppu=(im.pixelsPerUnit||1);
       cux=im.width/ppu; cuy=im.height/ppu; }catch(e){}
  const g=window.__l2CoreRef&&window.__l2CoreRef();
  let nd=(g&&g.getDrawableCount)?g.getDrawableCount():null;
  return JSON.stringify({nx:(cux===null?null:cux/2), ny:(cuy===null?null:cuy/2),
                         nd:nd, areas:areas});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

JS_LIVE = r"""(()=>{try{
  return JSON.stringify(window.__L2_HITLIVE?window.__L2_HITLIVE():[]);
}catch(e){return '[]'}})()"""


def jload(raw, default=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def in_canvas(box, nx, ny):
    """box=[x0,y0,x1,y1] 与画布 [-nx,nx]×[-ny,ny] 是否相交。"""
    if not box or nx is None or ny is None:
        return None
    return not (box[2] < -nx or box[0] > nx or box[3] < -ny or box[1] > ny)


def snapshot(pg):
    d = jload(pg.ev(JS_BOXES), {})
    if d.get('err'):
        return None
    nx, ny = d.get('nx'), d.get('ny')
    out = {}
    for a in (d.get('areas') or []):
        cv = a.get('canvas') or {}
        if not cv:
            out[a['name']] = {'box': None, 'in': False}
            continue
        box = [cv.get('x0'), cv.get('y0'), cv.get('x1'), cv.get('y1')]
        out[a['name']] = {'box': box, 'in': in_canvas(box, nx, ny)}
    live = set(str(x) for x in (jload(pg.ev(JS_LIVE), []) or []))
    return {'nx': nx, 'ny': ny, 'nd': d.get('nd'), 'areas': out, 'live': live}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='chaijun_6')
    ap.add_argument('--motions', type=int, default=3, help='测几个动作（0=全部 action 组）')
    ap.add_argument('--all-motions', action='store_true')
    ap.add_argument('--out', default='.diag/offcanvas_motion.json')
    a = ap.parse_args()

    hc = json.load(open(G('hitarea_class.json'), encoding='utf-8'))
    cls = hc.get(a.model) or {}
    acts = sorted({str(v.get('action')) for v in cls.values()
                   if v.get('action') and v.get('kind') in ('action', 'std-convention')})
    if not a.all_motions:
        acts = acts[:a.motions]
    print('=' * 94)
    print('出画区在动作后是否进画面：model=%s  动作 %d 个 %s' % (a.model, len(acts), acts[:6]))
    print('=' * 94)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    pg = cdp_helper.open_page(BASE + '?ship=' + a.model, win=(1400, 1000), tag='offcv')
    rep = {'model': a.model, 'motions': acts}
    try:
        ok, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + a.model,
                                          budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.1fs' % secs)
            return 2
        time.sleep(2.0)
        base = snapshot(pg)
        if not base:
            print('读 box 失败')
            return 2
        print('\n画布 V 空间：±%s (x) × ±%s (y)；drawable %s；区 %d'
              % (base['nx'], base['ny'], base['nd'], len(base['areas'])))
        out0 = [k for k, v in base['areas'].items() if v['in'] is False]
        in0 = [k for k, v in base['areas'].items() if v['in'] is True]
        print('静止态：画布内 %d 区 / **出画 %d 区** / 可见(HITLIVE) %d'
              % (len(in0), len(out0), len(base['live'])))
        rep['idle'] = {'in': len(in0), 'out': len(out0), 'live': len(base['live']),
                       'out_names': out0}

        ################ 逐个动作采样 ################
        entered = {}      # 出画区 → 首次进画面的动作
        left = {}         # 画布内区 → 首次出画的动作
        per_motion = []
        for m in acts:
            pr = pg.ev("(()=>{try{return window.__l2play? !!window.__l2play('%s'):'NO_ENTRY';}"
                       "catch(e){return 'EXC'}})()" % m)
            if pr is not True:
                per_motion.append({'motion': m, 'skip': 'play=%r' % (pr,)})
                print('  ⊘ %-22s play 返回 %r' % (m, pr))
                continue
            time.sleep(2.4)          # 播到中后段（动作一般 2~4s）
            s = snapshot(pg)
            if not s:
                per_motion.append({'motion': m, 'skip': 'snapshot fail'})
                continue
            e = [k for k in out0 if s['areas'].get(k, {}).get('in') is True]
            l = [k for k in in0 if s['areas'].get(k, {}).get('in') is False]
            for k in e:
                entered.setdefault(k, m)
            for k in l:
                left.setdefault(k, m)
            per_motion.append({'motion': m, 'entered': len(e), 'left': len(l),
                               'entered_names': e[:12], 'left_names': l[:12],
                               'live': len(s['live'])})
            print('  · %-22s 进画面 %2d 区 / 出画 %2d 区 / 可见 %d'
                  % (m, len(e), len(l), len(s['live'])))
            try:
                pg.ev("(()=>{try{return window.__l2play? !!window.__l2play('idle'):false}"
                      "catch(e){return false}})()")
                time.sleep(1.0)
            except Exception:  # noqa: BLE001
                pass

        rep['per_motion'] = per_motion
        rep['entered'] = entered
        rep['left'] = left
        rep['change_n'] = len(entered)
        rep['left_n'] = len(left)

        ################ 判据 ################
        print('\n' + '=' * 94)
        print('【判据 1】静止态出画的 %d 区里，**至少一个动作下进画面**的有 **%d 个**'
              % (len(out0), len(entered)))
        if entered:
            print('  阳性样本成立 ⇒ 「动画一开随部件进画面」得到**量化**证实：')
            for k, v in list(entered.items())[:10]:
                print('     %-14s ← 动作 %r' % (k, v))
        else:
            print('  阴性结果：这些区在所有测过的动作下都没进画面')
            print('  ⇒ 「动画一开就进画面」在本模型的这批动作上**不成立**')
        print('\n【对照】静止态在画布内的 %d 区里，播放后**出画**的有 **%d 个**'
              % (len(in0), len(left)))
        print('  对照必须在同量级（否则是取数时机问题，不是区本身的性质）'
              '  —— 这里 %d vs %d' % (len(entered), len(left)))
        print('=' * 94)

        json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), **rep,
                   'canvas': {'nx': base['nx'], 'ny': base['ny']}},
                  open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('落盘: %s' % a.out)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())