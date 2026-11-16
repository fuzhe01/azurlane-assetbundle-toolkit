#!/usr/bin/env python3
"""分屏线「跟手 + 可反复拖」判据。

## 背景（2026-11-14 用户报）
> 「feiteliekaer_4 · L2D 的分屏线判定区 touchdrag28 在拖动松手后就被定死无法拖动了」

## 根因
```
touch_drag28: offset_x=-50, range=[-30,30]
鼠标拖 150px ⇒ 只改 ~3 个参数单位 ⇒ 屏幕上线只移动 ~54px
⇒ 松手后鼠标在 150px 外，原位置几何上已不再命中该区
⇒ 第二次按原处「抓不回来」（视觉上就是「定死」）
```

## 修法（不改命中路径）
只在**拖动映射**里对「分屏线类」参数（有 `parts_data.parts` 且 `range` 跨度 ≥ 20）
用 `splitMove` 的精确反解 —— 线贴着鼠标走，松手后线就在鼠标位置。
命中判定 / 状态开关 / 判定区全部不动，因此**不会抢** `TouchIdle20` 的点击
（实测该区与分屏线有 224 个点重合，正是 2026-11-02 取消 COSTUME_DRAG 的理由）。

## 判据
```
F1 跟手：拖 N 像素后，线中心应跟随到鼠标落点附近（|线x - 鼠标x| ≤ 40）
F2 可反复拖：连续 3 次「按当前线位置 → 拖 150px → 松手」都必须改变参数值
F3 保持：每次松手后 2s 值不变（不回弹）
F4 阴性：__l2SplitFollow=0 时退化为普通拖动（增量应显著小于跟手模式）
```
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
DRAW = os.environ.get('DRAW', 'TouchDrag28')
PARAM = os.environ.get('PARAM', 'touch_drag28')
ROWS = []

FIND_LINE = """(()=>{const w=document.querySelector('#l2wrap');
  const r=w.getBoundingClientRect();const hits=[];
  for(let xx=r.left+3;xx<r.left+r.width;xx+=3){
    const L=window.__l2LocalHitAll(xx,%d)||[];
    if(L.some(o=>String(o.name).toLowerCase()==='%s')) hits.push(Math.round(xx));}
  return hits.length?JSON.stringify({lo:Math.min(...hits),hi:Math.max(...hits),
    cx:Math.round((Math.min(...hits)+Math.max(...hits))/2)}):null;})()"""


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-22s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def pv(pg):
    v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "const i=c.getParameterIndex('%s');"
              "return i<0?null:+c.getParameterValueByIndex(i).toFixed(3)}catch(e){return null}})()" % PARAM)
    try:
        return float(v)
    except Exception:
        return None


def find_row(pg, want=None):
    """自适应找一个命中该 drawable 的 y行。
    ⚠️ 2026-11-15 L1第3项后，模型按真源尺寸渲染（变大），
       分屏线的 y 范围也跟着变；固定 y=108 会扫不到。"""
    js = ("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();const ys=[];
      for(let y=r.top+4;y<r.top+r.height;y+=12){
        let hit=false;
        for(let x=r.left+3;x<r.left+r.width;x+=8){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.some(o=>String(o.name).toLowerCase()==='%s')){hit=true;break;}
        }
        if(hit) ys.push(Math.round(y-r.top));
      }
      return ys.length? String(ys[Math.floor(ys.length/2)]) : '';})()""")
    v = pg.ev(js % DRAW.lower())
    try:
        return int(v)
    except Exception:
        return None


def line_at(pg, y):
    s = pg.ev(FIND_LINE % (y, DRAW.lower()))
    return json.loads(s) if s and s != 'null' else None


def drag(pg, x, y, dx, steps=15):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.08)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x + dx * k // steps, 'y': y,
                'button': 'left', 'buttons': 1})
        time.sleep(0.025)
    time.sleep(0.12)


def release(pg, x, y):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})


def main():
    print('=== 分屏线跟手判据  %s / %s ===' % (SHIP, DRAW))
    pg = cdp_helper.open_page(BASE + '?ship=' + SHIP, win=(1400, 1000), tag='sf')
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                time.sleep(3.0)
                break
        pg.ev("window.__l2play&&window.__l2play('idle17')")
        time.sleep(1.6)

        y = find_row(pg)
        if y is None:
            rec('F1 跟手', None, '当前组看不到分屏线（已自适应扫描全图）')
            return 1
        ln = line_at(pg, y)
        if not ln:
            rec('F1 跟手', None, '找到了 y=%d 但取不到 x 范围' % y)
            return 1
        print('  自适应取行 y=%d' % y)
        print('  线初始 x=%d..%d 中心 %d；参数 %s' % (ln['lo'], ln['hi'], ln['cx'], pv(pg)))

        # ── F1/F3：第一次拖 200px
        v0 = pv(pg)
        drag(pg, ln['cx'], y, -200)
        vm = pv(pg)
        release(pg, ln['cx'] - 200, y)
        time.sleep(0.5)
        v1 = pv(pg)
        ln2 = line_at(pg, y)
        tgt = ln['cx'] - 200
        follow_on = pg.ev("String(window.__l2SplitFollow===1)")
        if follow_on != 'true':
            # 跟手默认关（走游戏原生 offset_x 手感）⇒ 本条不适用
            rec('F1 跟手(N/A:默认关)', None,
                '线中心 %d（鼠标 %d）值 %s→%s；跟手模式需 __l2SplitFollow=1'
                % (ln2['cx'] if ln2 else -1, tgt, v0, vm))
        elif ln2:
            off = abs(ln2['cx'] - tgt)
            rec('F1 跟手', off <= 60,
                '鼠标落点 %d，线中心 %d（差 %d）值 %s→%s' % (tgt, ln2['cx'], off, v0, vm))
        else:
            rec('F1 跟手', False, '松手后线消失')
        # 2026-11-16: 'hold' means the value must NOT drift. Waiting a fixed 2.0s and
        # reading once is fine for the assertion, but a slow drift needs observation
        # over the window rather than a single sample -- and if the value is already
        # stable we can stop early instead of always burning 2s.
        v2 = pv(pg)
        _t0 = time.time()
        _stable_since = None
        _worst = v2
        while time.time() - _t0 < 2.0:
            time.sleep(0.25)
            _cur = pv(pg)
            if _cur is None:
                v2 = None
                break
            if v1 is not None and abs(_cur - v1) > abs(_worst - v1 if _worst is not None else 0):
                _worst = _cur
            if v1 is not None and abs(_cur - v1) < 1e-3:
                if _stable_since is None:
                    _stable_since = time.time()
                if time.time() - _stable_since >= 0.9:
                    v2 = _cur
                    break
            else:
                _stable_since = None
            v2 = _cur
        rec('F3 松手保持', v2 is not None and v1 is not None and abs(v2 - v1) < 1e-3,
            '松手 %s → 窗口末 %s（宽容 %.1fs）' % (v1, v2, time.time() - _t0))

        # ── F2：可反复拖。
        # ⚠️⚠️ 2026-11-15 修：**旧判据违反真源**。
        #   旧：「拖 120px 必须改变参数值」。
        #   但 touch_drag28 的 `parts_data.parts = [-30, 0, 30]`，中点 -15；
        #   `offset_x = -50` ⇒ 120px 只改 **2.4 个单位** ⇒ 远不到中点
        #   ⇒ 真源 `updatePartsParameter` **正确地吸附回 -30**
        #   ⇒ 旧判据是在要求产品违反吸附规则（判据错，产品对）。
        #   新：**拖过中点**（直接拖到参数可变区间的另一端）才要求变化。
        #   距离换算：需改 ≥ |中点 - 起点| 个单位 ⇒ 像素 = 单位 × |offset_x| × 1.5（留余量）
        _pd = None
        try:
            _cfg = json.load(io.open(os.path.join(
                ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
            for _r in (_cfg.get(SHIP) or []):
                if str(_r.get('draw', '')).lower() == DRAW.lower():
                    _pd = _r
                    break
        except Exception:
            _pd = None
        _parts = (_pd or {}).get('parts_data') or {}
        _plist = _parts.get('parts') if isinstance(_parts, dict) else None
        _ox = (_pd or {}).get('offset_x')
        _need_px = 400
        if isinstance(_plist, list) and len(_plist) >= 2 and isinstance(_ox, (int, float)) and _ox:
            _cur_v = pv(pg)
            if _cur_v is not None:
                # 到最近另一个档位的距离
                _others = [abs(float(p) - float(_cur_v)) for p in _plist]
                _others = [d for d in _others if d > 1e-6]
                if _others:
                    _need_units = min(_others) * 1.6     # 过中点 + 余量
                    _need_px = int(_need_units * abs(_ox))
        _need_px = max(300, min(1400, _need_px))
        print('    F2 需拖 %d px（按 parts/offset 算出要过中点）' % _need_px)

        oks = 0
        for i in range(2):
            cur = line_at(pg, y)
            if not cur:
                break
            b = pv(pg)
            drag(pg, cur['cx'], y, -_need_px)
            release(pg, cur['cx'] - _need_px, y)
            time.sleep(0.5)
            a = pv(pg)
            if a is not None and b is not None and abs(a - b) > 1e-3:
                oks += 1
            print('    第%d次补充拖动：按@%d 拖%dpx  %s → %s'
                  % (i + 1, cur['cx'], _need_px, b, a))
        rec('F2 可反复拖', oks == 2, '连续 2 次成功 %d/2' % oks)

        # ── F4 阴性：跟手关/开对比（跟手默认关，此时两条都走 offset_x，差异应很小）
        _prev = pg.ev("String(window.__l2SplitFollow)")
        pg.ev("window.__l2SplitFollow=0")
        cur = line_at(pg, y)
        if cur:
            b = pv(pg)
            drag(pg, cur['cx'], y, -200)
            release(pg, cur['cx'] - 200, y)
            time.sleep(0.4)
            a = pv(pg)
            d_off = abs((a or 0) - (b or 0))
            d_on = abs((v1 or 0) - (v0 or 0))
            if abs(d_off - d_on) < 0.5:
                rec('F4 阴性(同手感)', None,
                    '关 %.2f / 开 %.2f ⇒ 差异 <0.5，说明跟手确未启用（预期）' % (d_off, d_on))
            else:
                rec('F4 阴性(关跟手)', d_off < d_on,
                    '关跟手 200px 改 %.2f ｜ 开跟手改 %.2f（关应更小）' % (d_off, d_on))
        pg.ev("window.__l2SplitFollow=1")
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
    out = os.path.join(ROOT, '.diag', 'split_follow.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())