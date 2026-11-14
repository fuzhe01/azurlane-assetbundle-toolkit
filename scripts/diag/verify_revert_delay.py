#!/usr/bin/env python3
"""判据：`revert` 的**延迟 + 平滑**回弹是否与真源一致。

## 真源（`live2ddrag.lua`，逐字）
```lua
setParameterRevert():                       -- :282-287  松手时调用
    if revert > 0 then
        parameterToStart     = revert / 1000       -- 延迟（秒）
        parameterSmoothTime  = smoothRevert        -- 平滑时长
    end

checkReset():                               -- :927-955  每帧调用
    if not _active and parameterToStart then
        if parameterToStart > 0 then
            parameterToStart = parameterToStart - Time.deltaTime   -- ★ 每帧递减
        end
        if parameterToStart <= 0 then
            setTargetValue(startValue)         -- ★ 到点后把目标值设为 startValue
            ...
```
⇒ 两段语义：
1. **延迟** `revert` 毫秒内**参数完全不动**（仍是松手时的值）
2. 延迟到后，目标变 startValue，再由 `updateParameterValue` 用
   `CustomSmoothValue`（**线性**，`live2dextend.lua:156-164`）走 `smoothRevert` 毫秒到位

## 判据（读载荷，不看状态标签）
```
① 延迟窗口内不动：松手后 0.5×revert 毫秒处的值 == 松手瞬间的值
② 延迟后会动：     松手后 1.5×revert 毫秒处的值 != 松手瞬间的值（且朝 start 走）
③ 最终到位：       松手后 revert+smooth+余量 处 == start_value
④ 阴性：revert<=0 的行**不得**回弹（值应保持）
```

## 采样方式
用 CDP 逐帧轮询读数（每 8~15ms 一次），把整条轨迹记录下来，
而不是只读几个固定时刻 —— 这样才能看出「延迟窗口」和「线性段」的形状。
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
MODEL = os.environ.get('M', 'ankeleiqi_2')
DRAW = os.environ.get('DRAW', 'TouchDrag2')
PARAM = os.environ.get('PARAM', 'touch_drag2')
REVERT_MS = int(os.environ.get('REVERT', '1'))
SMOOTH_MS = int(os.environ.get('SMOOTH', '500'))


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def pv(pg):
    js = ("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "const i=c.getParameterIndex('" + PARAM + "');"
          "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}catch(e){return null}})()")
    v = pg.ev(js)
    try:
        return float(v)
    except Exception:
        return None


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='revert')
    try:
        for _ in range(40):
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                break
        time.sleep(3.5)
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(1.5)

        pts = jl(pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
          const r=w.getBoundingClientRect();const out=[];
          for(let y=r.top+3;y<r.top+r.height&&out.length<3;y+=8)
            for(let x=r.left+3;x<r.left+r.width&&out.length<3;x+=8){
              const L=window.__l2LocalHitAll(x,y)||[];
              if(L.some(o=>String(o.name).toLowerCase()==='%s')) out.push([Math.round(x),Math.round(y)]);}
          return JSON.stringify(out)})()""" % DRAW.lower()), [])
        print('模型 %s / %s / %s  revert=%dms smooth=%dms'
              % (MODEL, DRAW, PARAM, REVERT_MS, SMOOTH_MS))
        print('可点坐标 %d 个' % len(pts))
        if not pts:
            print('⊘ 该区无可点坐标，换模型')
            return 3

        start0 = pv(pg)
        print('起始 = %s' % start0)

        # 拖动（按轴试四方向，取能改变值的那个）
        best = None
        for dx, dy in ((150, 0), (-150, 0), (0, 150), (0, -150)):
            x, y = pts[0]
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.06)
            for k in range(1, 16):
                pg.cmd('Input.dispatchMouseEvent',
                       {'type': 'mouseMoved', 'x': x + dx * k // 15,
                        'y': y + dy * k // 15, 'button': 'left', 'buttons': 1})
                time.sleep(0.025)
            time.sleep(0.12)
            peak = pv(pg)
            if peak is not None and start0 is not None and abs(peak - start0) > 1e-3:
                best = (x, y, dx, dy, peak)
                # 保持按下，标记松手点
                with open(os.path.join(ROOT, '.diag', '_pending_release.json'), 'w') as f:
                    json.dump({'x': x + dx, 'y': y + dy}, f)
                print('  有效方向 (%+d,%+d)：峰值 = %s' % (dx, dy, peak))
                break
            # 无效：松开再来
            pg.cmd('Input.dispatchMouseEvent',
                   {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
                    'clickCount': 1, 'buttons': 1})
            time.sleep(0.7)
            pg.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(0.8)

        if not best:
            print('⊘ 四方向都没改变值')
            return 3

        x, y, dx, dy, peak = best
        hold_v = pv(pg)
        print('松手前 = %s' % hold_v)

        # ── 松手并立刻开始逐帧采样
        t0 = time.perf_counter()
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseReleased', 'x': x + dx, 'y': y + dy, 'button': 'left',
                'clickCount': 1, 'buttons': 1})
        traj = []
        end_at = (REVERT_MS + SMOOTH_MS + 400) / 1000.0
        while True:
            el = (time.perf_counter() - t0) * 1000
            if el > (REVERT_MS + SMOOTH_MS + 600):
                break
            traj.append((el, pv(pg)))
        # （上面循环由 el 控制，不 sleep；CDP 往返 ~5-10ms 自然形成采样间隔）

        print()
        print('回弹轨迹（前 26 个采样点）:')
        for el, v in traj[:26]:
            print('  %7.1f ms  %s' % (el, v))
        print('  ... 共 %d 个采样点，末值 %s' % (len(traj), traj[-1][1]))

        # ── 判据
        tl = [t for t, v in traj if v is not None]
        vl = [v for t, v in traj if v is not None]
        if not vl:
            print('⊘ 采样全空')
            return 3

        def at(ms):
            cand = [(abs(t - ms), v) for t, v in zip(tl, vl)]
            cand.sort()
            return cand[0][1] if cand else None

        half = REVERT_MS * 0.5
        # ⚠️ 不能用 1.5×revert 作"延迟后已动"的采样点：`revert=1ms` 时它等于 1.5ms，
        #    而 CDP 往返本身就是 5~10ms ⇒ **采样精度抓不到**（这是判据粒度问题，不是缺陷）。
        #    改用 max(3×revert, revert+40ms)：既在延迟窗口之后，又给采样精度留余量。
        onehalf = max(REVERT_MS * 3.0, REVERT_MS + 40.0)
        final_ms = REVERT_MS + SMOOTH_MS + 250

        v_half = at(half)
        v_1h = at(onehalf)
        v_final = at(final_ms)
        sv = start0 if start0 is not None else 0

        # ① 延迟窗口内不动
        c1 = (v_half is not None and hold_v is not None
              and abs(v_half - hold_v) < max(1e-3, abs(hold_v) * 0.02))
        # ② 延迟后会动（且朝 start 走）
        toward = (v_1h is not None and hold_v is not None
                  and abs(v_1h - sv) < abs(hold_v - sv) - 1e-6)
        c2 = toward
        # ③ 最终到位
        c3 = (v_final is not None and abs(v_final - sv) < max(5e-3, abs(sv) * 0.02))

        print()
        print('=' * 74)
        print('  revert=%dms smooth=%dms  起始=%s  松手前=%s' % (REVERT_MS, SMOOTH_MS, sv, hold_v))
        print('  ① 延迟窗口内不动 (%.1fms = %s，期望≈%s)   %s'
              % (half, v_half, hold_v, 'PASS' if c1 else 'FAIL'))
        print('  ② 延迟后朝 start 走 (%.1fms = %s)          %s'
              % (onehalf, v_1h, 'PASS' if c2 else 'FAIL'))
        print('  ③ 最终到位 (%dms = %s，期望≈%s)            %s'
              % (final_ms, v_final, sv, 'PASS' if c3 else 'FAIL'))

        out = os.path.join(ROOT, '.diag', 'revert_traj.json')
        json.dump({'model': MODEL, 'draw': DRAW, 'param': PARAM,
                   'revert_ms': REVERT_MS, 'smooth_ms': SMOOTH_MS,
                   'start': sv, 'hold': hold_v,
                   'criteria': {'c1_delay_hold': c1, 'c2_moves': c2, 'c3_final': c3},
                   'traj': traj},
                  io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0 if (c1 and c2 and c3) else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
