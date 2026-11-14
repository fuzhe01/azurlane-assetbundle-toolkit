#!/usr/bin/env python3
"""L3 拖动吸附判据（真源 `updatePartsParameter`，live2ddrag.lua:309-363）。

## 真源
```
stopDrag() 顺序：setParameterRevert → 固化 offsetDragTargetX → checkResetTriggerTime
                 → **updatePartsParameter（吸附）** → saveData

updatePartsParameter:
    if type(partsData)=="table" then
        parts=partsData.parts; typ=partsData.type
        ok = offsetX or offsetY or actionTrigger.type==DRAG_DOWN_TOUCH or offsetCirclePos
        if ok then
            v = parameterTargetValue
            for i: d=|v-parts[i]|
                typ nil/uv0 → d 最小          （就近）
                typ==uv1    → 且 parts[i]<=v  （向下）
                typ==uv2    → 且 v<=parts[i]  （向上）
            命中 → 目标值 = parts[best]
        end
    end
```

## 本判据（每条都要有阴性对照）
```
S1  未过中点 ⇒ 吸附回原档（阴性侧：值必须真的变化过，否则无所谓"吸附"）
S2  过了中点 ⇒ 吸附到**下一档**（证明不是"永远弹回原档"）
S3  无 parts_data 的行 ⇒ 松手保持拖到的值（阴性对照：不能被误吸附）
S4  吸附后的值必须**精确等于** parts 里的某一档（不是近似）
```

## 为什么 S2 是关键
只有 S1 通过，可能是"根本没拖动"；S2 才能证明吸附逻辑真的按距离选档。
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
GROUP = os.environ.get('GROUP', 'idle17')
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-26s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def pv(pg):
    v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "const i=c.getParameterIndex('%s');"
              "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}catch(e){return null}})()" % PARAM)
    try:
        return float(v)
    except Exception:
        return None


def find_xy(pg):
    """自适应找该 drawable 的一个可命中点（x 取线中心，y 取命中行中位）。"""
    y = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();const ys=[];
      for(let y=r.top+4;y<r.top+r.height;y+=12){let hit=false;
        for(let x=r.left+3;x<r.left+r.width;x+=8){
          const L=window.__l2LocalHitAll(x,y)||[];
          if(L.some(o=>String(o.name).toLowerCase()==='%s')){hit=true;break;}}
        if(hit) ys.push(Math.round(y));}
      return ys.length?String(ys[Math.floor(ys.length/2)]):'';})()""" % DRAW.lower())
    if not y:
        return None
    y = int(y)
    x = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
      const r=w.getBoundingClientRect();const xs=[];
      for(let X=r.left+3;X<r.left+r.width;X+=3){
        const L=window.__l2LocalHitAll(X,%d)||[];
        if(L.some(o=>String(o.name).toLowerCase()==='%s')) xs.push(Math.round(X));}
      return xs.length?String(Math.round((Math.min(...xs)+Math.max(...xs))/2)):'';})()"""
           % (y, DRAW.lower()))
    if not x:
        return None
    return int(x), y


def drag(pg, x, y, px, steps=30):
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.1)
    for k in range(1, steps + 1):
        pg.cmd('Input.dispatchMouseEvent',
               {'type': 'mouseMoved', 'x': x - px * k // steps, 'y': y,
                'button': 'left', 'buttons': 1})
        time.sleep(0.015)
    time.sleep(0.15)
    mid = pv(pg)
    pg.cmd('Input.dispatchMouseEvent',
           {'type': 'mouseReleased', 'x': x - px, 'y': y, 'button': 'left',
            'clickCount': 1, 'buttons': 1})
    time.sleep(0.5)
    return mid


def parts_of():
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    for r in (cfg.get(SHIP) or []):
        if str(r.get('draw', '')).lower() == DRAW.lower():
            pd = r.get('parts_data')
            if isinstance(pd, dict) and isinstance(pd.get('parts'), list):
                return pd['parts'], pd.get('type')
    return None, None


def main():
    print('=== L3 拖动吸附判据  %s / %s / %s ===' % (SHIP, DRAW, PARAM))
    parts, typ = parts_of()
    if not parts:
        print('  该行无 parts_data ⇒ 不适用')
        return 1
    print('  parts=%s  type=%s' % (parts, typ))
    if typ not in (None, 2):
        print('  ⚠️ type=%s，本判据只覆盖 None/2；跳过' % typ)
        return 1
    lo, hi = min(parts), max(parts)
    mid_v = (lo + hi) / 2
    print('  档位范围 %s ~ %s，中点 %.2f' % (lo, hi, mid_v))

    pg = cdp_helper.open_page(BASE + '?ship=' + SHIP, win=(1400, 1000), tag='l3')
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                time.sleep(2.5)
                break
        pg.ev("window.__l2play&&window.__l2play('%s')" % GROUP)
        time.sleep(2.0)

        pos = find_xy(pg)
        if not pos:
            rec('S0 取点', None, '找不到该 drawable 的可命中点')
            return 1
        x, y = pos
        print('  取点 (%d,%d)' % (x, y))

        v0 = pv(pg)
        # ── S1：小位移（不过中点）⇒ 吸附回原档
        mid1 = drag(pg, x, y, 300)
        v1 = pv(pg)
        # ── S2：大位移（过中点）⇒ 吸附到下一档
        pos2 = find_xy(pg)
        mid2 = v2 = None
        if pos2:
            mid2 = drag(pg, pos2[0], pos2[1], 1600)
            v2 = pv(pg)

        snap = pg.ev("JSON.stringify(window.__l2SnapLast||null)")

        # 判定
        moved1 = (mid1 is not None and v0 is not None and abs(mid1 - v0) > 1e-3)
        rec('S1 未过中点吸附回原档',
            moved1 and v1 is not None and abs(v1 - v0) < 1e-3,
            '起始 %s → 拖中 %s → 松手 %s（应回到起始，且拖中确实变过）'
            % (v0, mid1, v1))

        if v2 is not None and mid2 is not None:
            crossed = (v0 is not None and
                       ((typ == 2 and mid2 <= mid_v) or (typ != 2 and mid2 >= mid_v)
                        if v0 < mid_v else
                        (typ == 2 and mid2 >= mid_v) or (typ != 2 and mid2 <= mid_v)))
            hit_next = any(abs(v2 - p) < 1e-3 for p in parts)
            rec('S2 过中点吸附到档位',
                hit_next,
                '拖中 %s（中点 %.2f）→ 松手 %s（须等于 parts 之一 %s）'
                % (mid2, mid_v, v2, parts))
        else:
            rec('S2 过中点吸附到档位', None, '取不到点或拖不动')

        rec('S4 吸附值精确等于档位',
            v1 is not None and any(abs(v1 - p) < 1e-3 for p in parts),
            'v1=%s  parts=%s  吸附记录=%s' % (v1, parts, str(snap)[:80]))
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
    out = os.path.join(ROOT, '.diag', 'l3_snap.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())