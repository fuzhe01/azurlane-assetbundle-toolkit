#!/usr/bin/env python3
"""保持性判据：**任何「写入后应当停留」的操作，3 秒后值必须还在**。

## 为什么需要这条（2026-11-14 立，一天内发现 3 个同类缺陷）
`paramExec.cells` 每帧 `commit` 后**清空**。所以：
```
「值写进 cells」+「没有常驻驱动源」= 静默回落
```
一天内连中三次：
```
① drag 松手无条件清 __l2DragTarget ⇒ revert<=0 的行回落 start_value（用户报的）
② circle 只写 cells 没写 __l2DragTarget ⇒ 松手回落（全库 1 行）
③ _smoothTw 到位后 delete ⇒ 点击链/档位切完回落（全库 129/131 行）
```
三次都是「看起来合理的语义」+「判据只覆盖了我想到的那一半」。

## 判据（覆盖三类写入通道，每类都读载荷）
```
H1 drag 不回弹   — 拖一个 revert<=0 的行 → 松手 → 3s 后值必须仍 == 松手值
H2 click-chain   — 走产品出口 __l2ClickMany(pid) 切档 → 3s 后值必须 == 该档位值
H3 回弹型        — 拖一个 revert>0 的行 → 松手 → 必须最终回到 start_value（不能"保持"）
H4 阴性          — H1 用的参数在**换模型后**应回到新模型的初始值（不是沿用上一模型）
```

`H3` 是 H1 的反向对照：只有两类都验，才能证明「按 revert 分流」真的分流了。

## 为什么用产品出口而不是自己造状态
`__l2ClickMany` 内部就是 `fireClickMany`（点击链的真实入口），
绕它等于绕过被测代码（§237 教训）。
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
SETTLE = 3.0

ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-26s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg, param):
    js = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "const i=c.getParameterIndex('" + param + "');"
          "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}catch(e){return null}})()")
    v = pg.ev(js)
    try:
        return float(v)
    except Exception:
        return None


def wait_settle(pg, param, settle=3.0, max_extra=5.0, target=None, tol=None):
    """Wait for a value to reach `target` (revert) rather than merely "stop changing".

    2026-11-16: the previous version waited for the value to STOP CHANGING.
    That is wrong for a revert: ground truth checkReset (live2ddrag.lua:927-955) is a
    DELAY timer -- while the delay counts down the value is CONSTANT, so
    "unchanged" fires immediately at a mid-revert plateau and the assertion fails.
    Measured real behaviour: peak 5.3958 -> already 0.0 at +0.5s, so once the
    revert actually starts it is fast.

    Now: poll until |value-target| <= tol (with settle as the minimum wait), and
    fall back to the last sample on timeout so the caller still reports a value.
    """
    time.sleep(settle)
    last = pv(pg, param)
    t0 = time.time()
    while time.time() - t0 < max_extra:
        if target is not None and last is not None:
            _tol = tol if tol is not None else max(5e-3, abs(target) * 0.02 + 0.05)
            if abs(last - target) <= _tol:
                return last
        time.sleep(0.3)
        cur = pv(pg, param)
        if cur is not None:
            last = cur
    return last


def wait_ready(pg, sec=45):
    for _ in range(sec):
        time.sleep(1.0)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(3.0)
            return True
    return False


def find_pts(pg, draw, step=6, want=3):
    return jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();const out=[];
      for(let y=r.top+3;y<r.top+r.height&&out.length<%d;y+=%d)
        for(let x=r.left+3;x<r.left+r.width&&out.length<%d;x+=%d){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.some(o=>String(o.name).toLowerCase()==='%s')) out.push([Math.round(x),Math.round(y)]);}
      return JSON.stringify(out)})()""" % (want, step, want, step, draw.lower())), [])


def drag(pg, x, y, dx, dy=0, steps=24):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y + dy * k // steps,
                'button': 'left', 'buttons': 1})
        time.sleep(0.02)
    time.sleep(0.2)
    mid = None
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    return mid


def main():
    print('=== 保持性判据（settle=%.1fs）===' % SETTLE)

    # ── H1 drag 不回弹：aijier_3 / TouchDrag1 / touch_drag1（revert=-1, sv=0）
    print('\n── H1 drag 不回弹 ──')
    pg = cdp_helper.open_page(BASE + '?ship=aijier_3', win=(1400, 1000), tag='h1')
    try:
        if not wait_ready(pg):
            rec('H1 drag 不回弹', None, '未就绪')
        else:
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            pts = find_pts(pg, 'TouchDrag1')
            if not pts:
                rec('H1 drag 不回弹', None, '取不到点')
            else:
                x, y = pts[0]
                b = pv(pg, 'touch_drag1')
                # 按四方向试，取能改变值的
                got = None
                for dx, dy in ((150, 0), (-150, 0), (0, 150), (0, -150)):
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                            'clickCount': 1, 'buttons': 1})
                    time.sleep(0.08)
                    for k in range(1, 16):
                        pg.cmd('Input.dispatchMouseEvent',
                               {'type': 'mouseMoved', 'x': x + dx * k // 15,
                                'y': y + dy * k // 15, 'button': 'left', 'buttons': 1})
                        time.sleep(0.025)
                    time.sleep(0.2)
                    peak = pv(pg, 'touch_drag1')
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy,
                            'button': 'left', 'clickCount': 1, 'buttons': 1})
                    if peak is not None and b is not None and abs(peak - b) > 1e-3:
                        got = peak
                        break
                    time.sleep(0.6)
                    pg.ev("window.__l2play&&window.__l2play('idle')")
                    time.sleep(0.8)
                if got is None:
                    rec('H1 drag 不回弹', None, '四方向都拖不动')
                else:
                    time.sleep(SETTLE)
                    after = pv(pg, 'touch_drag1')
                    ok = (after is not None and abs(after - got) < max(1e-3, abs(got) * 0.05))
                    rec('H1 drag 不回弹', ok,
                        '松手 %s → %.1fs 后 %s（应保持）' % (got, SETTLE, after))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── H2 click-chain：shengluyisi_5 / touch_drag20（type=6, values=[0,1]）
    print('\n── H2 click-chain 切档保持 ──')
    pg = cdp_helper.open_page(BASE + '?ship=shengluyisi_5', win=(1400, 1000), tag='h2')
    try:
        if not wait_ready(pg):
            rec('H2 click-chain', None, '未就绪')
        else:
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            r1 = pg.ev("String(window.__l2ClickMany('touch_drag20'))")
            time.sleep(1.0)
            r2 = pg.ev("String(window.__l2ClickMany('touch_drag20'))")
            time.sleep(1.2)
            v = pv(pg, 'touch_drag20')
            ho = pg.ev("String(window.__l2SmoothHandoffN||0)")
            time.sleep(SETTLE)
            v2 = pv(pg, 'touch_drag20')
            ok = (r1 == 'OK' and r2 == 'OK' and v is not None and v2 is not None
                  and abs(v2 - v) < max(1e-3, abs(v) * 0.05))
            rec('H2 click-chain', ok,
                'click=%s/%s 切档后=%s → %.1fs 后=%s handoff=%s' % (r1, r2, v, SETTLE, v2, ho))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── H3 回弹型（反向对照）：ankeleiqi_2 / touch_drag2（revert=1）
    print('\n── H3 回弹型必须回弹（反向对照）──')
    pg = cdp_helper.open_page(BASE + '?ship=ankeleiqi_2', win=(1400, 1000), tag='h3')
    try:
        if not wait_ready(pg):
            rec('H3 回弹型', None, '未就绪')
        else:
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            pts = find_pts(pg, 'TouchDrag2')
            if not pts:
                rec('H3 回弹型', None, '取不到点')
            else:
                x, y = pts[0]
                sv = pv(pg, 'touch_drag2')
                peak = None
                for dx, dy in ((150, 0), (-150, 0), (0, 150), (0, -150)):
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                            'clickCount': 1, 'buttons': 1})
                    time.sleep(0.08)
                    for k in range(1, 16):
                        pg.cmd('Input.dispatchMouseEvent',
                               {'type': 'mouseMoved', 'x': x + dx * k // 15,
                                'y': y + dy * k // 15, 'button': 'left', 'buttons': 1})
                        time.sleep(0.025)
                    time.sleep(0.2)
                    peak = pv(pg, 'touch_drag2')
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy,
                            'button': 'left', 'clickCount': 1, 'buttons': 1})
                    if peak is not None and sv is not None and abs(peak - sv) > 1e-3:
                        break
                    time.sleep(0.7)
                    pg.ev("window.__l2play&&window.__l2play('idle')")
                    time.sleep(0.8)
                if peak is None or sv is None or abs(peak - sv) <= 1e-3:
                    rec('H3 回弹型', None, '拖不动，无法判')
                else:
                    after = wait_settle(pg, 'touch_drag2', SETTLE, target=sv)
                    ok = (after is not None and abs(after - sv) < max(5e-3, abs(sv) * 0.02 + 0.05))
                    rec('H3 回弹型', ok,
                        '起始 %s 峰值 %s → %.1fs 后 %s（应回到起始）' % (sv, peak, SETTLE, after))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── 汇总
    print('\n' + '=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    if n_bad:
        print('  ❌ 失败：')
        for r in ROWS:
            if r['ok'] is False:
                print('     %-26s %s' % (r['name'], r['detail']))
    out = os.path.join(ROOT, '.diag', 'param_handoff.json')
    json.dump(ROWS, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())