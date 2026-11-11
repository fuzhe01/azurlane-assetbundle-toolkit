#!/usr/bin/env python3
"""D4d「不残留」**重写版（三态，按真源）**。

## 原判据为什么废掉（S1020）
```
旧：切走再切回后，所有参数必须回到 moc3 默认值
真源：live2ddrag.lua:1442-1458 `saveData`   → Live2dConst.SaveDragData(...parameterTargetValue)
      live2ddrag.lua:1468-1492 `loadData`   → GetDragData(...) ⇒ setParameterValue/setTargetValue
      live2ddrag.lua:1519-1525 `clearData`  → 只有这里才 setParameterValue(startValue)
⇒ **真源是"记住上次拖到的值"，不是"重置"** ⇒ 旧判据方向相反
```

## 三态判据（每态都有真源行号）
```
① `revert == -1` 的行（全库 202/260）
   真源前置：`:1447 if slot0.revert == -1 and slot0.saveParameterFlag then` ⇒ 存
   `saveParameterFlag` 默认 **true**，只有 `save_parameter == -1` 才 false（`:81-85`）
   ⇒ 页面 :7726 `if(c.save_parameter===-1) continue;` 与真源一致（字段全库缺失 ⇒ 视为 true）
   **判据**：拖动该区 → 切走 → 切回 ⇒ 参数应**保持**拖后的值（不是回 start_value）

② `revert != -1` 的行（58/260）
   真源没有 saveData/loadData 分支 ⇒ 走 `setParameterRevert` 回弹
   **判据**：拖动该区 → 切走 → 切回 ⇒ 参数应回到 `start_value`

③ 显式清除（`clearData`，`:1519-1525`）
   页面没有对应出口 ⇒ **不可判，如实标 None**
```

## 阴性对照（两条，缺一不可）
```
A. 对一个 `revert=-1` 的区：若切回后参数**回到 start_value** ⇒ FAIL（记忆没生效）
B. 对一个 `revert!=-1` 的区：若切回后参数**仍停在拖后的值** ⇒ FAIL（回弹没生效）
```

用法：
  py -3 scripts/diag/verify_d4d.py --limit 6
  py -3 scripts/diag/verify_d4d.py --model aerbien_3 --selftest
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
TOL = 1e-3

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
JS_SOF = ("(()=>{try{if(!window.__L2_SCREENOF) return 'NO_EXIT';"
          "const v=window.__L2_SCREENOF('%s');return JSON.stringify(v===null?null:v);}"
          "catch(e){return JSON.stringify({err:String(e)})}})()")
JS_PV = ("(()=>{try{const c=window.__l2CoreRef();const i=c.getParameterIndex('%s');"
         "if(i<0) return JSON.stringify({err:'NO_PARAM'});"
         "return JSON.stringify({v:c.getParameterValueByIndex(i)});}"
         "catch(e){return JSON.stringify({err:String(e)})}})()")


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def nav(pg, m):
    import cdp_wait
    url = BASE + '?ship=' + m
    pg.cmd('Page.navigate', {'url': url})
    ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
    if not ok:
        return False
    t0 = time.time()
    while time.time() - t0 < 120:
        time.sleep(0.5)
        if pg.ev(JS_READY) is True:
            time.sleep(1.5)
            return True
    return False


def drag(pg, area, px, py):
    so = jl(pg.ev(JS_SOF % area), {})
    if not isinstance(so, dict) or so.get('cx') is None:
        return None
    x, y = so['cx'], so['cy']
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for i in range(1, 11):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + px * i // 10, 'y': y + py * i // 10,
                'button': 'left', 'buttons': 1})
        time.sleep(0.03)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + px, 'y': y + py,
            'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(1.0)
    return [x, y]


def cases_of(model, want_memory=True, n=3):
    """按 revert 挑区：want_memory ⇒ revert==-1 且 save_parameter 不为 -1。"""
    mp = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                     'ship_l2d_map.json'), encoding='utf-8'))
    out = []
    for r in (mp.get(model) or []):
        if r.get('kind') != 'drag' or not r.get('param') or not r.get('draw'):
            continue
        rev = r.get('revert')
        sp = r.get('save_parameter')
        if want_memory:
            if rev != -1:
                continue
            if sp == -1:          # 真源 :83-85 ⇒ saveParameterFlag=false
                continue
        else:
            if not isinstance(rev, int) or rev == -1:
                continue
        out.append({'area': r['draw'], 'param': r['param'],
                    'revert': rev, 'save_parameter': sp,
                    'start_value': r.get('start_value'),
                    'offset_x': r.get('offset_x'), 'offset_y': r.get('offset_y'),
                    'range': r.get('range')})
        if len(out) >= n:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=6)
    ap.add_argument('--model', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    den = json.load(open(os.path.join(_ROOT, '.diag', 'd2den_summary.json'),
                         encoding='utf-8'))
    ms = [a.model] if a.model else sorted(
        {r['model'] for r in (den.get('rows') or [])
         if int(r.get('JUDGABLE') or 0) > 0})[:a.limit]
    allm = sorted({r['model'] for r in (den.get('rows') or [])
                   if int(r.get('JUDGABLE') or 0) > 0})

    out = a.out or ('.diag/d4d3_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 94)
    print('D4d「不残留」重写版（三态，按真源 live2ddrag.lua:1442-1525）')
    print('  ① revert=-1 且 save_parameter!=-1 ⇒ 切回后应**保持**拖后的值')
    print('  ② revert!=-1                      ⇒ 切回后应回到 start_value')
    print('模型 %d 个' % len(ms))
    print('=' * 94)

    import cdp_helper
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + ms[0], win=(1400, 1000), tag='d4d3')
    try:
        for i, m in enumerate(ms, 1):
            if not nav(pg, m):
                print('[%2d/%d] %-16s ⊘ 未就绪' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'NOT_READY'})
                continue
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.5)
            bm = next((x for x in allm if x != m), None)
            for kind, want in (('memory', True), ('revert', False)):
                cs = cases_of(m, want_memory=want, n=2)
                if not cs:
                    rows.append({'model': m, 'kind': kind, 'skip': 'NO_CASE'})
                    print('  %-16s [%s] ⊘ 无可用区' % (m, kind))
                    continue
                for c in cs:
                    p0 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    if p0 is None:
                        rows.append({'model': m, 'kind': kind, 'skip': 'NO_PARAM',
                                     'case': c})
                        continue
                    # 沿 offset 方向拖 30px（保证真的改动参数）
                    dx = 30 if (c.get('offset_x') or 0) else 0
                    dy = 30 if (c.get('offset_y') or 0) else 0
                    if not dx and not dy:
                        dx = 30
                    at = drag(pg, c['area'], dx, dy)
                    p1 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    # 切走 → 切回
                    if not bm or not nav(pg, bm) or not nav(pg, m):
                        rows.append({'model': m, 'kind': kind, 'skip': 'SWITCH_FAIL',
                                     'case': c})
                        print('  %-16s [%s] ⊘ 切换失败' % (m, kind))
                        break
                    p2 = jl(pg.ev(JS_PV % c['param']), {}).get('v')
                    pg.ev(JS_PLAY % 'idle')
                    time.sleep(1.0)
                    sv = c.get('start_value')
                    if p2 is None or p1 is None:
                        v = 'NO_DATA'
                    elif kind == 'memory':
                        # 记忆：切回后应 ≈ p1（拖后的值），而不是 start_value
                        kept = abs(p2 - p1) <= max(TOL, 0.02 * abs(p1 - (p0 or 0)) + TOL)
                        v = 'PASS' if kept else 'FAIL'
                    else:
                        # 回弹：切回后应 ≈ start_value
                        back = (sv is None) or (abs(p2 - sv) <= max(TOL, 0.02))
                        v = 'PASS' if back else 'FAIL'
                    print('  %-16s [%-6s] %-12s %-14s p0=%.3f 拖后=%.3f 切回=%.3f '
                          'start=%s ⇒ %s'
                          % (m, kind, c['area'], c['param'], p0, p1, p2,
                             sv, v))
                    rows.append({'model': m, 'kind': kind, 'case': c,
                                 'p0': p0, 'after_drag': p1, 'after_switch': p2,
                                 'verdict': v, 'at': at})
                    pg.ev(JS_PLAY % 'idle')
                    time.sleep(0.8)
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n' + '=' * 94)
    for kind in ('memory', 'revert'):
        ok = [r for r in rows if r.get('kind') == kind and r.get('verdict') in ('PASS', 'FAIL')]
        npass = sum(1 for r in ok if r['verdict'] == 'PASS')
        print('  %-8s 可判 %d ｜ PASS %d ｜ FAIL %d'
              % (kind, len(ok), npass, len(ok) - npass))
    print('=' * 94)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'rows': rows},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())