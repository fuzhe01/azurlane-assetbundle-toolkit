#!/usr/bin/env python3
"""S1007：实测 `offset` 判据修复（S1006）—— 读**参数值**，不读组名。

## 为什么不能读组名（审核第九轮 P2-1 的教训）
```
拖动路径**根本不播动作**（真源这 8 行 action_trigger 空串；页面 onUp 第一分支 return）
⇒ 拿 `currentGroup` 前后比，永远 'idle' → 'idle' ⇒ 问了错问题
⇒ 必须读 `core.getParameterValueById(param)` 的前后差
```

## 判据（三点，缺一不可）
```
① 负 offset 的区（wuqi_3_hx/TouchDrag7, offset_y=-2, range=±180）
   修前：off/200      ⇒ 拖 20px 参数约动 0.1
   修后：off/(-2)     ⇒ 拖 20px 参数约动 10
   ⇒ 修后的 |Δ| 必须显著大于修前（≥10×）
② 正 offset 的区（xinzexi_3/TouchDrag4, offset_y=100）
   修前修后应**行为一致**（正数本来就不走兜底）——这是阳性对照
③ offset 缺失的区（xinzexi_3/TouchDrag5, offset_y=None）
   仍兜底 200 ⇒ 修前修后一致 ——这是阴性对照
```

## 用法
  py -3 scripts/diag/verify_offset_fix.py
  py -3 scripts/diag/verify_offset_fix.py --model wuqi_3_hx --area TouchDrag7 --param touch_drag7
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
# ★ 读参数值（拖动路径不播动作，只能看参数）
JS_PV = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
         "const i=c.getParameterIndex('%s');"
         "if(i<0) return JSON.stringify({err:'NO_PARAM'});"
         "return JSON.stringify({v:c.getParameterValueByIndex(i),"
         "lo:c.getParameterMinimumValue(i),hi:c.getParameterMaximumValue(i)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


CASES = [
    # (model, area, param, axis, 期望：修后 |Δ| 远大于修前)
    ('wuqi_3_hx', 'TouchDrag7', 'touch_drag7', 'y', 'negative'),
    ('xinzexi_3', 'TouchDrag4', 'touch_drag4', 'y', 'positive'),
    ('xinzexi_3', 'TouchDrag5', 'touch_drag5', 'y', 'none'),
]


def drag_one(pg, area, param, axis, px=252, py=0):
    """按住 → 沿 axis 移动 (px,py) → 抬起；返回参数前后值。"""
    so = jl(pg.ev(JS_SOF % area), {})
    if not isinstance(so, dict) or so.get('cx') is None:
        return None, 'SCREENOF 无点'
    x, y = so['cx'], so['cy']
    b = jl(pg.ev(JS_PV % param), {})
    if b.get('err'):
        return None, 'param 读不到：%s' % b['err']
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    steps = 10
    for i in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + px * i // steps, 'y': y + py * i // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.03)
    c = jl(pg.ev(JS_PV % param), {})
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + px, 'y': y + py,
            'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.6)
    return {'before': b.get('v'), 'during': c.get('v'), 'lo': b.get('lo'),
            'hi': b.get('hi'), 'at': [x, y]}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='')
    ap.add_argument('--area', default='')
    ap.add_argument('--param', default='')
    ap.add_argument('--out', default='.diag/offset_fix.json')
    a = ap.parse_args()

    cases = CASES
    if a.model and a.area and a.param:
        cases = [(a.model, a.area, a.param, 'y', 'manual')]

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    cur = None
    pg = cdp_helper.open_page(BASE + '?ship=' + cases[0][0], win=(1400, 1000), tag='offv')
    try:
        for m, ar, prm, axis, kind in cases:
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
            # ═══ S1007b：先读起始值，按位置选方向（上一版往上拖时 TD7 起始就在上限 180）═══
            _b0 = jl(pg.ev(JS_PV % prm), {})
            _v0, _lo0, _hi0 = _b0.get('v'), _b0.get('lo'), _b0.get('hi')
            _dirs = []
            try:
                _span = float(_hi0) - float(_lo0)
                if _span > 0:
                    if _v0 >= float(_hi0) - 0.1 * _span:
                        _dirs = [-20]
                    elif _v0 <= float(_lo0) + 0.1 * _span:
                        _dirs = [20]
                    else:
                        _dirs = [20, -20]
            except Exception:  # noqa: BLE001
                _dirs = [20, -20]
            if not _dirs:
                _dirs = [20, -20]
            _best = None
            for _dy in _dirs:
                r, err = drag_one(pg, ar, prm, axis, px=0, py=_dy)
                if err:
                    continue
                _d = (r['during'] - r['before']) if (r.get('during') is not None
                                                    and r.get('before') is not None) else 0.0
                if _best is None or abs(_d) > abs(_best[0]):
                    _best = (_d, r, _dy)
                pg.ev(JS_PLAY % 'idle')
                time.sleep(0.8)
            if _best is None:
                r, err = None, 'drag 全部失败'
            else:
                _, r, _used = _best
                err = None
                r['dir'] = _used
            if err:
                print('%-14s %-12s ⊘ %s' % (m, ar, err))
                rows.append({'model': m, 'area': ar, 'param': prm, 'kind': kind,
                             'error': err})
                continue
            d = (r['during'] - r['before']) if (r.get('during') is not None
                                                and r.get('before') is not None) else None
            print('%-14s %-12s %-16s %8.3f → %8.3f  Δ=%s  (range %s..%s) [%s]'
                  % (m, ar, prm, r['before'], r['during'],
                     ('%.3f' % d) if d is not None else '?', r['lo'], r['hi'], kind))
            rows.append({'model': m, 'area': ar, 'param': prm, 'kind': kind,
                         'before': r['before'], 'during': r['during'], 'delta': d,
                         'lo': r['lo'], 'hi': r['hi'], 'at': r['at']})
            pg.ev(JS_PLAY % 'idle')
            time.sleep(0.8)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n=== 判据 ===')
    neg = [x for x in rows if x['kind'] == 'negative' and x.get('delta') is not None]
    if neg:
        d = abs(neg[0]['delta'])
        # 修前预期 ~0.1（off/200）；修后预期 ~10（off/(-2)）
        print('  ① 负 offset（TD7 offset_y=-2）：|Δ|=%.3f' % d)
        print('     修前预期 ~0.1（20/200） · 修后预期 ~10（20/2）')
        print('     ⇒ %s' % ('OK（|Δ|>1，说明除数不再是兜底 200）' if d > 1
                             else '✗ 仍约等于修前（除数可能仍是 200）'))
    pos = [x for x in rows if x['kind'] == 'positive' and x.get('delta') is not None]
    if pos:
        print('  ② 正 offset（TD4 offset_y=100，阳性对照）：|Δ|=%.3f'
              % abs(pos[0]['delta']))
        print('     ⇒ 应约 0.2（20/100），与修前一致')
    none_ = [x for x in rows if x['kind'] == 'none' and x.get('delta') is not None]
    if none_:
        print('  ③ 无 offset（TD5，阴性对照）：|Δ|=%.3f' % abs(none_[0]['delta']))
        print('     ⇒ 应约 0.1（20/200 兜底），与修前一致')
    json.dump(rows, open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('  落盘: %s（.diag 内，未入库）' % a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())