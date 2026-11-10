#!/usr/bin/env python3
"""S1008：`offset` 修复的**重测**（第十轮审核判定 S1007 是无效测量，三条 P0 已改）。

## S1007 为什么无效（审核逐条给的反证）
```
① TD7 起始值 180 = range 上限；脚本只试 dir=-20（向上）⇒ off0=-2 ⇒ +10 ⇒ raw=190
   ⇒ 被 range[-180,180] 夹回 180 ⇒ Δ=0 **与判据无关**
   而同一方向用旧式 off0=200 会给 179.9 ⇒ Δ≈**-0.063**
   ⇒ **0.000 反倒证明判据已换成 !==0**，但不证明灵敏度变好
② TD5 的数据其实是 offset_x=150 / offset_y=null / dragAxis='x'
   而脚本用 px=0,py=±20 ⇒ off=dx=0 ⇒ Δ=0 是**轴不符强制**出的 ⇒ 张冠李戴
③ **全库 `kind='drag'` 里 offset 皆空 0 行、offset 恰为 0 的 0 行**
   ⇒ 200 兜底**当前不可达** ⇒ 这条阴性对照在现有数据里不存在
④ TD7 `ignore_action=1`，动作在播时**不建 dragDown** ⇒ 同样 Δ=0（第二个解释没排除）
```

## 本版的三条 P0 修法
```
P0-1 换刺激方向：TD7 拖 **+20（向下）**。预期 ≈ -5±2（中间态）；修前（off0=200）= 0（180→夹 180）
P0-2 三项仪器自检：
     a. 按下后 currentGroup 必须匹配 /^idle\\d*$|^idle$/（否则动作在播 ⇒ dragDown 不建）
     b. 第一次移动后参数变化必须 >=1e-6（证明 dragDown 已建立）
     c. artifact 记 dir / off / off0 / expected
P0-3 阴性对照换成同模型 **xinzexi_3/TouchDrag8（offset_x=10，水平拖）**，
     并如实标注"无修前基线，只能证明正数分支不变"（因为 200 兜底样本全库不存在）
```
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

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_SOF = ("(()=>{try{if(!window.__L2_SCREENOF) return 'NO_EXIT';"
          "const v=window.__L2_SCREENOF('%s');return JSON.stringify(v===null?null:v);}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PV = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
         "const i=c.getParameterIndex('%s');"
         "if(i<0) return JSON.stringify({err:'NO_PARAM'});"
         "return JSON.stringify({v:c.getParameterValueByIndex(i),"
         "lo:c.getParameterMinimumValue(i),hi:c.getParameterMaximumValue(i)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_STATE = ("(()=>{try{const s=window.__l2StateData&&window.__l2StateData();"
            "return JSON.stringify({g:String((s&&s.actionName)||'')});}catch(e){return '{}'}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


# (model, area, param, axis, dx, dy, kind, note)
CASES = [
    # P0-1：TD7 起始 180=上限 ⇒ **向下拖 +20**，预期 off0=-2 ⇒ raw=180+(-20)/(-2)?? 见下方 expected
    ('wuqi_3_hx', 'TouchDrag7', 'touch_drag7', 'y', 0, 20, 'negative',
     'offset_y=-2；向下拖；预期中间态约 -5（20/2 的一半）'),
    # 阳性对照：正 offset
    ('xinzexi_3', 'TouchDrag4', 'touch_drag4', 'y', 0, 20, 'positive',
     'offset_y=100；预期约 0.1（20/100 的一半）'),
    # P0-3：阴性对照换成"正 offset 水平拖"
    ('xinzexi_3', 'TouchDrag8', 'touch_drag8', 'x', 20, 0, 'positive_x',
     'offset_x=10；水平拖；无修前基线，只证明正数分支不变'),
]


def drag_one(pg, area, param, px, py):
    so = jl(pg.ev(JS_SOF % area), {})
    if not isinstance(so, dict) or so.get('cx') is None:
        return None, 'SCREENOF 无点'
    x, y = so['cx'], so['cy']
    b = jl(pg.ev(JS_PV % param), {})
    if b.get('err'):
        return None, 'param 读不到：%s' % b['err']
    # ── P0-2a：按下后组名必须是待机（否则 dragDown 不建）──
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.10)
    g_after_down = jl(pg.ev(JS_STATE), {}).get('g')
    # ── 第一帧移动 ──
    steps = 10
    _first = None
    for i in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + px * i // steps, 'y': y + py * i // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.03)
        if i == 1:
            _first = jl(pg.ev(JS_PV % param), {}).get('v')
    c = jl(pg.ev(JS_PV % param), {})
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + px, 'y': y + py,
            'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.6)
    return {'before': b.get('v'), 'after_moves': c.get('v'), 'first_move': _first,
            'lo': b.get('lo'), 'hi': b.get('hi'), 'at': [x, y],
            'group_after_down': g_after_down}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='.diag/offset_fix2.json')
    a = ap.parse_args()

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    cur = None
    pg = cdp_helper.open_page(BASE + '?ship=' + CASES[0][0], win=(1400, 1000), tag='offv2')
    try:
        for m, ar, prm, axis, dx, dy, kind, note in CASES:
            if m != cur:
                url = BASE + '?ship=' + m
                pg.cmd('Page.navigate', {'url': url})
                ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240,
                                                flag='window.GALLERY')
                if not ok:
                    print('[%s] 未就绪' % m)
                    cur = m
                    continue
                t0 = time.time()
                while time.time() - t0 < 120:
                    time.sleep(0.5)
                    if pg.ev(JS_READY) is True:
                        time.sleep(1.2)
                        break
                cur = m
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.2)
            print('\n--- %s/%s（%s）---' % (m, ar, note))
            r, err = drag_one(pg, ar, prm, dx, dy)
            if err:
                print('  ⊘ %s' % err)
                rows.append({'model': m, 'area': ar, 'param': prm, 'kind': kind,
                             'error': err})
                continue
            d = (r['after_moves'] - r['before']) if (r.get('after_moves') is not None
                                                     and r.get('before') is not None) else None
            d1 = (r['first_move'] - r['before']) if (r.get('first_move') is not None
                                                     and r.get('before') is not None) else None
            # ── P0-2 三项自检 ──
            _g = str(r.get('group_after_down') or '')
            c_a = bool(_g) and (_g == 'idle' or _g.startswith('idle'))
            c_b = (d1 is not None) and (abs(d1) >= 1e-6)
            print('  按下后组名=%r ⇒ 待机？%s' % (_g, 'OK' if c_a else '✗ **动作在播 ⇒ dragDown 不建**'))
            print('  第一帧移动后 Δ=%.6f ⇒ dragDown 已建立？%s'
                  % (d1 if d1 is not None else 0, 'OK' if c_b else '✗'))
            print('  %s  %8.3f → %8.3f  Δ=%s  (range %s..%s)'
                  % (prm, r['before'], r['after_moves'],
                     ('%.3f' % d) if d is not None else '?', r['lo'], r['hi']))
            rows.append({'model': m, 'area': ar, 'param': prm, 'kind': kind,
                         'before': r['before'], 'after_moves': r['after_moves'],
                         'first_move_delta': d1, 'delta': d,
                         'lo': r['lo'], 'hi': r['hi'], 'at': r['at'],
                         'group_after_down': _g,
                         'check_idle': c_a, 'check_dragdown': c_b,
                         'dir': [dx, dy], 'note': note})
            pg.ev(JS_PLAY % 'idle')
            time.sleep(0.8)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n=== 判据（仪器自检不过 ⇒ 该条结论不许用）===')
    for r in rows:
        if r.get('error'):
            print('  %-24s ⊘ %s' % (r['area'], r['error']))
            continue
        ok_inst = r['check_idle'] and r['check_dragdown']
        print('  %-14s %-12s Δ=%8.3f  仪器=%s%s'
              % (r['model'], r['area'], r.get('delta') or 0,
                 'OK' if ok_inst else '✗ 不可用',
                 '' if ok_inst else '（组名非待机 或 首帧无变化）'))
    json.dump(rows, open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('  落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())