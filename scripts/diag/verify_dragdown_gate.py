#!/usr/bin/env python3
"""S1010：按审核第十一轮的**替换判据**定位 dragDown 的真门（一条用例定案）。

## 前一版为什么无效（审核 P0-1）
```
verify_offset_fix2.py 把 `abs(Δ)>=1e-6` 命名为 `check_dragdown`，
产物里**没有任何 dragDown 观测** ⇒ "首帧 Δ=0 ⇒ dragDown 未建"是 Δ 的同义反复
产品里**已有直接出口**：`window.__l2DragState()` → {dragging, hasDragDown, cfgDraw}（index.html:11432）
```

## 替换判据（五步，每步都能否证）
```
1. 播 idle 后**冻结**观察
2. P = __L2_SCREENOF(区)                      —— 屏幕点
3. 按下**之前**先断言 __L2_LOCALHIT(P.cx,P.cy) === 该区名
   ⚠️ 必须用 `__L2_LOCALHIT`（吃**屏幕坐标**，index.html:6205 → localHit）
      不能用 `__L2_HIT`（index.html:6135 = hitAt，吃 **V 空间 ±40**）—— 这是 S926 修过的坑
4. press → 50ms 内读 __l2DragState()          —— hasDragDown 才是"建没建"
5. 再 10 步移动 → 读 core.getParameterValueById —— Δ 才是"写没写"
```
## 判读（互斥）
```
HIT ≠ 区名                      ⇒ **上游门**（取样点已经不在该区，①②③都还没轮到）
HIT == 区名 且 hasDragDown=false ⇒ 才轮到 ①②③（此时再读 stateTrigger / dgCount）
HIT == 区名 且 hasDragDown=true 且 Δ=0 ⇒ **真第四道门**（写/夹紧），此时才能量 off0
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
# ★ 吃屏幕坐标（localHit），不是 hitAt
JS_LOCALHIT = ("(()=>{try{if(!window.__L2_LOCALHIT) return 'NO_EXIT';"
               "return JSON.stringify(window.__L2_LOCALHIT(%d,%d)||null);}"
               "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PV = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
         "const i=c.getParameterIndex('%s');"
         "if(i<0) return JSON.stringify({err:'NO_PARAM'});"
         "return JSON.stringify({v:c.getParameterValueByIndex(i),"
         "lo:c.getParameterMinimumValue(i),hi:c.getParameterMaximumValue(i)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_DRAGSTATE = ("(()=>{try{if(typeof window.__l2DragState!=='function') return 'NO_EXIT';"
                "return JSON.stringify(window.__l2DragState());}"
                "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


CASES = [
    ('xinzexi_3', 'TouchDrag4', 'touch_drag4', 0, 20, 'TD4 大区 offset_y=100（已知能拖）'),
    ('wuqi_3_hx', 'TouchDrag7', 'touch_drag7', 0, 20, 'TD7 细 marker offset_y=-2'),
    ('xinzexi_3', 'TouchDrag8', 'touch_drag8', 20, 0, 'TD8 细 marker offset_x=10 水平拖'),
]


def probe_one(pg, model, area, param, dx, dy, note):
    print('\n=== %s / %s ===\n    %s' % (model, area, note))
    pg.ev(JS_PLAY % 'idle')
    time.sleep(1.5)
    # ② 取样点
    so = jl(pg.ev(JS_SOF % area), {})
    if not isinstance(so, dict) or so.get('cx') is None:
        print('  ② SCREENOF → 无点（%r）' % (so,))
        return {'model': model, 'area': area, 'verdict': 'NO_SCREENOF'}
    x, y = so['cx'], so['cy']
    # ③ 按下前断言该点真的命中该区（用 LOCALHIT，屏幕坐标）
    hit = jl(pg.ev(JS_LOCALHIT % (x, y)), None)
    hit_name = hit if isinstance(hit, str) else None
    hit_ok = (hit_name is not None and str(hit_name).lower().replace('_', '')
              == area.lower().replace('_', ''))
    print('  ② 取样点 (%d,%d)' % (x, y))
    print('  ③ __L2_LOCALHIT(该点) = %r ⇒ 命中本区？%s'
          % (hit_name, 'OK' if hit_ok else '✗ **上游门：该点已不在本区**'))
    # ④ press + 50ms 读 dragState
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.05)
    ds = jl(pg.ev(JS_DRAGSTATE), {})
    print('  ④ __l2DragState() = %s' % json.dumps(ds, ensure_ascii=False)[:160])
    b = jl(pg.ev(JS_PV % param), {})
    # ⑤ 10 步移动 + 读参数
    steps = 10
    for i in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * i // steps, 'y': y + dy * i // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.03)
    c = jl(pg.ev(JS_PV % param), {})
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy,
            'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.5)
    d = (c.get('v') - b.get('v')) if (c.get('v') is not None and b.get('v') is not None) else None
    print('  ⑤ %s %.3f → %.3f  Δ=%s' % (param, b.get('v') or 0, c.get('v') or 0,
                                          ('%.4f' % d) if d is not None else '?'))
    # 判读
    if not hit_ok:
        v = 'UPSTREAM_NOT_ON_AREA'
    elif ds.get('hasDragDown') is False:
        v = 'BLOCKED_BEFORE_DRAGDOWN'
    elif ds.get('hasDragDown') is True and d is not None and abs(d) < 1e-6:
        v = 'FOURTH_GATE_WRITE'
    elif ds.get('hasDragDown') is True:
        v = 'OK_WRITTEN'
    else:
        v = 'UNKNOWN'
    print('  ⇒ **%s**' % v)
    pg.ev(JS_PLAY % 'idle')
    time.sleep(0.8)
    return {'model': model, 'area': area, 'param': param, 'at': [x, y],
            'localhit': hit_name, 'hit_ok': hit_ok, 'drag_state': ds,
            'before': b.get('v'), 'after': c.get('v'), 'delta': d, 'verdict': v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='.diag/dragdown_gate.json')
    a = ap.parse_args()

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    cur = None
    pg = cdp_helper.open_page(BASE + '?ship=' + CASES[0][0], win=(1400, 1000), tag='dgate')
    try:
        for m, ar, prm, dx, dy, note in CASES:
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
            rows.append(probe_one(pg, m, ar, prm, dx, dy, note))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n=== 汇总 ===')
    for r in rows:
        print('  %-14s %-12s %s' % (r.get('model'), r.get('area'), r.get('verdict')))
    json.dump(rows, open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('  落盘: %s' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())