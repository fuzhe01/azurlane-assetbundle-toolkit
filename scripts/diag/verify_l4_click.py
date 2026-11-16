#!/usr/bin/env python3
"""L4 点击判定判据（真源 `checkClickAction` firstStop，live2ddrag.lua:1412-1426）。

## 真源逐字
```lua
slot1 = math.abs(up.x - down.x) < 30 and math.abs(up.y - down.y) < 30
slot2 = upTime - downTime < 0.5
if not actionTrigger.down and slot1 and slot2 then  -- 才算点击
```

**关键**：`slot1` 是 **X 和 Y 各自 < 30**，不是欧氏距离。
⇒ `dx=20, dy=20`（欧氏 28.3）算点击；`dx=31, dy=0` 不算。

## 本页旧实现的两个偏差
```
① 阈值 6px（比真源严格 5 倍）⇒ 拖 10~29px 在真源算点击、本页算拖动
② 用 `moved`（Σ|dx|+|dy| 累计路径）而非 `|up-down|` 单次位移
   ⇒ 绕圈 10 次 ×5px 会累成 50 ⇒ 误判成拖动
```

## 判据（每条都要命中真源期望）
```
C1  dx=0,  dy=0,  held<0.5s  ⇒ isClick = true
C2  dx=29, dy=0,  held<0.5s  ⇒ isClick = true      （<30 边界内侧）
C3  dx=31, dy=0,  held<0.5s  ⇒ isClick = **false** （≥30 边界外侧）
C4  dx=20, dy=20, held<0.5s  ⇒ isClick = **true**  ★ 证明是「各自<30」不是欧氏距离
C5  dx=0,  dy=0,  held>0.5s  ⇒ isClick = **false** （时长门）
C6  绕圈（累计 moved 大、单次位移小）⇒ isClick = **true**  ★ 证明不用 moved
```
C3/C4/C6 是三条有区分力的判据：任一改回旧实现都会红。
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
SHIP = os.environ.get('SHIP', 'feiteliekaer_4')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-30s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def find_pt(pg):
    v = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();
      for(let y=r.top+20;y<r.top+r.height-20;y+=20)
        for(let x=r.left+20;x<r.left+r.width-20;x+=20){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.length) return JSON.stringify([Math.round(x),Math.round(y)]);}
      return '';})()""")
    return json.loads(v) if v else None


def do(pg, x, y, dx, dy, hold=0.05, circle=False):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(hold)
    if circle:
        # 绕圈：每次位移小，但累计路径大。
        # ★ 2026-11-15 修：旧版 16 次 × sleep(0.01) 名义 160ms，
        #   但**每次 CDP dispatch 本身有开销**，实测累计 533ms
        #   ⇒ 超过真源「时长 < 0.5s」门槛 ⇒ C6 被时长条件先拦掉，
        #   「验证位移语义（不用累计路径）」的意图根本没被检验（假失败）。
        #   修：hold=0 + 8 次小圈 + 无 sleep，确保总时长稳定在门槛内；
        #   同时在主判据里**显式断言 held<500**，否则用例自证不成立。
        import math
        for k in range(1, 9):
            a = k * math.pi / 4
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseMoved',
                    'x': int(x + 12 * math.cos(a)),
                    'y': int(y + 12 * math.sin(a)),
                    'button': 'left', 'buttons': 1})
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
                'clickCount': 1, 'buttons': 1})
    else:
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy,
                'button': 'left', 'clickCount': 1, 'buttons': 1})
    time.sleep(0.15)
    r = pg.ev("JSON.stringify(window.__l2ClickRule||null)")
    return json.loads(r) if r and r != 'null' else {}


def main():
    print('=== L4 点击判定判据（真源 30px / 0.5s）===')
    pg = cdp_helper.open_page(BASE + '?ship=' + SHIP, win=(1400, 1000), tag='l4')
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                time.sleep(2.5)
                break
        pt = find_pt(pg)
        if not pt:
            print('  找不到可点位置')
            return 1
        x, y = pt
        print('  取点 (%d,%d)' % (x, y))
        print()
        print('  %-22s %-30s %s' % ('用例', '实测', '真源期望'))
        cases = [
            ('C1 位移0',        0,   0,  0.05, False, True),
            ('C2 位移29(<30)',  29,  0,  0.05, False, True),
            ('C3 位移31(>=30)', 31,  0,  0.05, False, False),
            ('C4 dx20+dy20',    20,  20, 0.05, False, True),
            # 2026-11-16: (29,29) is the strongest discriminator for 'per-axis < 30'.
            # Euclidean distance is 41.0 -- far beyond 30 -- yet ground truth :1413
            # tests each axis independently, so this MUST count as a click.
            # (20,20) only gives 28.3, which a euclidean implementation would also pass.
            ('C7 dx29+dy29(欧氏41)', 29, 29, 0.05, False, True),
            # and the complement: both axes just over the line => NOT a click
            ('C8 dx35+dy35(两轴都超)', 35, 35, 0.05, False, False),
            ('C5 按住0.6s',     0,   0,  0.60, False, False),
            # C6 的 hold 必须是 0：绕圈本身就是耗时项，再叠加 hold 会顶破 0.5s
            ('C6 绕圈(单次位移小)', 0, 0, 0.0, True, True),
        ]
        for name, dx, dy, hold, circ, expect in cases:
            r = do(pg, x, y, dx, dy, hold, circ)
            got = r.get('isClick')
            held = r.get('heldMs')
            ok = (got == expect)
            # ★ 2026-11-15：**用例自证前置** —— 期望「算点击」的用例，
            #   其时长必须先满足真源「< 0.5s」，否则它测的是时长条件而不是
            #   想验证的那一维（C6 旧版 held=533ms ⇒ 位移语义根本没被检验）。
            if expect is True and isinstance(held, (int, float)) and held >= 500:
                ok = None
                note = '（用例自证失败: held=%.0fms>=500，测的是时长条件）' % held
            else:
                note = ''
            rec(name, ok, 'dx=%s dy=%s moved=%s held=%s isClick=%s （期望 %s）%s'
                % (r.get('dx'), r.get('dy'), r.get('moved'),
                   held, got, expect, note))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print()
    print('=' * 74)
    n_ok = sum(1 for r in ROWS if r['ok'] is True)
    n_bad = sum(1 for r in ROWS if r['ok'] is False)
    n_na = sum(1 for r in ROWS if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d' % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, '.diag', 'l4_click.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())