#!/usr/bin/env python3
"""L1 `IsLimitYPos` 半身偏移判据（真源 `mainlive2dpainting.lua:22-28` / `:161-170`）。

## 真源逐字
```lua
-- mainlive2dpainting.lua:22-28
GetHalfBodyOffsetY():
    if not IslimitYPos() then return 0 end           -- 非名单 ⇒ 0，完全无影响
    return MainPaintingShift.GetHalfBodyOffsetY(container.parent, live2dContainer)

-- mainpaintingshift.lua:31-33
GetHalfBodyOffsetY(slot0, slot1):
    return slot0.rect.height * -0.5 + 325 * slot1.localScale.y

-- mainlive2dpainting.lua:161-170  UpdateContainerPosition
    pos = _shift:GetL2dShift()
    if IslimitYPos() then pos.y = GetHalfBodyOffsetY() end      -- ★ 覆盖 y

-- mainpaintingshift.lua:27-29  IsLimitYPos
    slot0 == "biaoqiang" or "z23" or "lafei" or "lingbo" or "mingshi" or "xuefeng"
```

## 判据
```
Y1  名单内的模型（xuefeng_3 / z23_hx）⇒ __l2LimitYApplied > 0
Y2  名单外的模型（fengyun_4）        ⇒ __l2LimitYApplied === 0   ← 阴性对照
Y3  开关 __l2LimitYPos=0 ⇒ 名单内也不再应用                    ← 阴性对照
Y4  命中诊断 __l2LYP 的 base 必须等于 key 去掉 _N 后缀
```
Y2/Y3 是区分力所在：只有「该生效的生效、不该生效的不生效」才能证明这条分支真的按名单走。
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
NAMES = {'biaoqiang', 'z23', 'lafei', 'lingbo', 'mingshi', 'xuefeng'}
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-34s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.2)
            return True
    return False


def probe(pg):
    r = pg.ev("""(()=>{try{
      const m=window.__l2ModelRef();
      return JSON.stringify({y:+m.y.toFixed(2), lyp:window.__l2LYP||null,
        applied:window.__l2LimitYApplied||0, err:window.__l2LimitYErr||null});
    }catch(e){return JSON.stringify({err:String(e)})}})()""")
    try:
        return json.loads(r) if r else {}
    except Exception:
        return {}


def pick_models():
    """从画廊索引里挑一个名单内、一个名单外的模型。"""
    G = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'index.json'), encoding='utf-8'))
    inl, out = None, None
    LD = os.path.join(ROOT, 'Output', 'Live2D')
    for s in (G.get('ships') or []):
        for z in (s.get('skins') or []):
            if not isinstance(z, dict):
                continue
            k = z.get('key')
            if not isinstance(k, str) or not k:
                continue
            if not os.path.isdir(os.path.join(LD, k)):
                continue
            base = k.split('_')[0].lower()
            if base in NAMES and not inl:
                inl = k
            elif base not in NAMES and not out:
                out = k
        if inl and out:
            break
    return inl, out


def main():
    print('=== L1 IsLimitYPos 半身偏移判据 ===')
    m_in, m_out = pick_models()
    print('  名单内样本: %s   名单外样本: %s' % (m_in, m_out))
    if not m_in or not m_out:
        rec('Y0 取样本', None, '找不到合适的模型')
        return 1

    # ── Y1/Y4：名单内
    pg = cdp_helper.open_page(BASE + '?ship=' + m_in, win=(1200, 900), tag='ly1')
    try:
        if not wait_ready(pg):
            rec('Y1 名单内生效', None, 'not ready')
        else:
            o = probe(pg)
            base = m_in.split('_')[0].lower()
            rec('Y1 名单内生效', (o.get('applied') or 0) > 0,
                '%s y=%s applied=%s' % (m_in, o.get('y'), o.get('applied')))
            lyp = o.get('lyp') or {}
            rec('Y4 hit 诊断正确', lyp.get('hit') is True and lyp.get('base') == base,
                'lyp=%s（期望 base=%s hit=True）' % (lyp, base))

            # ── Y3 阴性：关掉开关
            pg.ev("(()=>{try{window.__l2LimitYApplied=0;window.__l2LimitYPos=0;}catch(e){}})()")
            pg.ev("window.dispatchEvent(new Event('resize'))")
            time.sleep(0.8)
            o2 = probe(pg)
            rec('Y3 阴性(开关关闭后不应用)', (o2.get('applied') or 0) == 0,
                '关 __l2LimitYPos 后 applied=%s（应为 0）' % o2.get('applied'))
            pg.ev("(()=>{try{window.__l2LimitYPos=1;}catch(e){}})()")
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── Y2 阴性：名单外
    pg = cdp_helper.open_page(BASE + '?ship=' + m_out, win=(1200, 900), tag='ly2')
    try:
        if not wait_ready(pg):
            rec('Y2 阴性(名单外不生效)', None, 'not ready')
        else:
            o = probe(pg)
            base = m_out.split('_')[0].lower()
            rec('Y2 阴性(名单外不生效)',
                (o.get('applied') or 0) == 0 and base not in NAMES,
                '%s base=%s applied=%s（应 0）' % (m_out, base, o.get('applied')))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── Y5/Y6：拖拽平移的 y 锁定（真源 mainpaintingview.lua:362-363）
    #   ```lua
    #   uv3._tf.localPosition = uv3.painting:IslimitYPos()
    #       and Vector3(slot2.x, uv3._tf.localPosition.y, 0)   -- y 保持不变
    #       or 完整移动
    #   ```
    def drag_pan(pg, dx, dy):
        """Ctrl+拖 = 平移画面（页面自己的语义）。"""
        def pos():
            # ⚠️ 2026-11-15：**try 快必须有闭合的 }**。
            #   旧写法 `try{...; return ...;` 直接接 `catch` ⇒ SyntaxError: Unexpected token 'catch'
            #   而它被 `try{...}catch(e){return ''}` 包着 ⇒ 返回空字符串 ⇒ `pos()` 返 None
            #   表现就是「取不到模型坐标」，看不出是探针自己写错了。
            r = pg.ev("(()=>{try{const m=window.__l2ModelRef();"
                      "return JSON.stringify({x:+m.x.toFixed(1),y:+m.y.toFixed(1)});"
                      "}catch(e){return ''}})()")
            try:
                return json.loads(r) if r else None
            except Exception:
                return None
        b = pos()
        for _ in range(8):
            if b: break
            time.sleep(0.4); b = pos()
        if not b: return None, None
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mousePressed', 'x': 600, 'y': 450, 'button': 'left',
                'clickCount': 1, 'buttons': 1, 'modifiers': 2})
        time.sleep(0.1)
        for k in range(1, 16):
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseMoved', 'x': 600 + dx * k // 15,
                    'y': 450 + dy * k // 15, 'button': 'left', 'buttons': 1,
                    'modifiers': 2})
            time.sleep(0.02)
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseReleased', 'x': 600 + dx, 'y': 450 + dy,
                'button': 'left', 'clickCount': 1, 'buttons': 1, 'modifiers': 2})
        time.sleep(0.4)
        return b, pos()

    pg = cdp_helper.open_page(BASE + '?ship=' + m_in, win=(1200, 900), tag='ly5')
    try:
        _rdy = wait_ready(pg)
        print('  [dbg] Y5 wait_ready=%s' % _rdy)
        if _rdy:
            b, a = drag_pan(pg, 90, 90)
            if not b or not a:
                rec('Y5 名单内拖拽锁 y', None, '取不到模型坐标')
            else:
              dy_moved = abs(a['y'] - b['y']); dx_moved = abs(a['x'] - b['x'])
              rec('Y5 名单内拖拽锁 y', dy_moved < 0.5 and dx_moved > 10,
                '%s x %s→%s (+Δ%.1f)  y %s→%s (Δ%.1f，应≈0)'
                % (m_in, b['x'], a['x'], dx_moved, b['y'], a['y'], dy_moved))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    pg = cdp_helper.open_page(BASE + '?ship=' + m_out, win=(1200, 900), tag='ly6')
    try:
        _rdy2 = wait_ready(pg)
        print('  [dbg] Y6 wait_ready=%s' % _rdy2)
        if _rdy2:
            b, a = drag_pan(pg, 90, 90)
            if not b or not a:
                rec('Y6 阴性(名单外两轴都动)', None, '取不到模型坐标')
            else:
              dy_moved = abs(a['y'] - b['y'])
              rec('Y6 阴性(名单外两轴都动)', dy_moved > 10,
                '%s y %s→%s (Δ%.1f，应>10)' % (m_out, b['y'], a['y'], dy_moved))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    # ── Y7：resize 后半身偏移重算（真源 AddScreenChangeTimer:133-151）
    #   真源靠 0.5s 轮询 Screen.width/height 变化后 Reset/UpdateContainerPosition；
    #   本页靠 `ResizeObserver(()=>refit(true))` 事件驱动 ⇒ refit 内调 apply ⇒ 重算。
    #   判据：改视口后 __l2LimitYApplied 必须递增（证明真的重算了）且 y 随之变化。
    pg = cdp_helper.open_page(BASE + '?ship=' + m_in, win=(1200, 900), tag='ly7')
    try:
        if wait_ready(pg):
            def st():
                r = pg.ev("(()=>{try{const m=window.__l2ModelRef();"
                          "return JSON.stringify({y:+m.y.toFixed(2),"
                          "applied:window.__l2LimitYApplied||0});"
                          "}catch(e){return ''}})()")
                try:
                    return json.loads(r) if r else None
                except Exception:
                    return None
            s0 = st()
            pg.cmd('Emulation.setDeviceMetricsOverride',
                   {'width': 900, 'height': 700, 'deviceScaleFactor': 1, 'mobile': False})
            time.sleep(1.5)
            s1 = st()
            pg.cmd('Emulation.clearDeviceMetricsOverride')
            time.sleep(1.0)
            if not s0 or not s1:
                rec('Y7 resize 后重算半身偏移', None, '取不到状态')
            else:
                rec('Y7 resize 后重算半身偏移',
                    s1['applied'] > s0['applied'] and abs(s1['y'] - s0['y']) > 0.5,
                    'y %s→%s  applied %s→%s'
                    % (s0['y'], s1['y'], s0['applied'], s1['applied']))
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
    out = os.path.join(ROOT, '.diag', 'l1_limitypos.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())