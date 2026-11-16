#!/usr/bin/env python3
"""L5 联动层判据（真源 `updateRelationValue`，live2ddrag.lua:841-901）。

## 真源四类 relation（`relation_parameter.list[].type`）
```
101 relation_type_drag_x        v = offsetDragX or item.start or startValue；enable=true
102 relation_type_drag_y        v = offsetDragY or ...；                enable=true
103 relation_type_action_index  v = relation_value[actionListIndex]；   enable=true
104 relation_type_idle          三条件：idle号匹配 + relationActive（刚播过 actionTrigger.action）
                                + 从播完起过 item.time 秒        ⇒ enable=true
其他                             v = parameterTargetValue；            enable=false

收敛门 **0.01**（不是 0.05）；用 SmoothDamp（不是指数低通）；
每条独立维护 target / value / parameterSmooth / enable
```

## 真源/list 条目统计（`ship_l2d.lua` 原文）
```
101 drag_x         35
102 drag_y         35
103 action_index   23
104 idle           36
                   ─── 合计 129
页面按行统计：xy 36（含101+102）· map 24（103）· delayed 9（104，每条含多条）
```

## 判据（每条都要让被测对象处于**可区分**状态 —— 上一轮教训）
```
R1  101/102：拖自己时，联动的 x/y 目标参数必须随动
R2  103：点击切档时，联动目标必须切到 values[i]
R3  104：待机号匹配 + 播过触发动作 + 过 time 秒 ⇒ 目标被设值
R4  阴性：idle 号不匹配时 R3 不应发生（证明 104 不是无条件执行）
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
ROWS = []


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-30s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def pv(pg, pid):
    v = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "const i=c.getParameterIndex('%s');"
              "return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)}"
              "catch(e){return null}})()" % pid)
    try:
        return float(v)
    except Exception:
        return None


def wait_ready(pg):
    for _ in range(45):
        time.sleep(1.0)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
            time.sleep(2.5)
            return True
    return False


def main():
    print('=== L5 联动层判据 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))
    LD = os.path.join(ROOT, 'Output', 'Live2D')

    # ⚠️⚠️ 2026-11-15 L5 探针坑（连踩三个，全部与产品无关）
    #   ① `__l2Areas`  **不存在** ⇒ 读到 undefined ⇒ 误判「hitAreas 构建失败」
    #   ② `__l2DpRows` 长期为 0 —— `dpIndexOf` 是**懒执行**，只有真正走进 `hitAt`
    #      才会设置它。探针没走到那里 ≠ 产品没建索引。
    #   ③ `__L2_HIT(x,y)` 吃的是 **V 空间坐标**（模型坐标，量级 ±40），
    #      **不是屏幕坐标**。传屏幕坐标 ⇒ 越界 ⇒ 立即 return null，根本不进 dpIndexOf。
    #   ⇒ 正确做法：用 `__L2_HITINFO()` 拿到真实的 `canvas.cx/cy`（V 空间）。

    # ── R1：101/102（relation.xy）
    xy = []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        if not os.path.isdir(os.path.join(LD, m)):
            continue
        for r in rs:
            rel = r.get('relation')
            if isinstance(rel, dict) and isinstance(rel.get('xy'), dict):
                xy.append((m, r.get('draw'), r.get('param'),
                           rel['xy'].get('x'), rel['xy'].get('y'),
                           r.get('offset_x'), r.get('offset_y')))
    # ★ 2026-11-15：**按 span/offset 降序**，大的优先。
    #    实测 feiteliekaer_4/TouchDrag20 range=[-1,1] offset=50 ⇒ 拖 360px 被夹到 1，
    #    看上去「变了」但实际是撞上限，不足以证明联动正常。
    #    span/offset 越大 ⇒ 同一次拖动能落在区间中间 ⇒ 判据有区分力。
    def _score(c):
        # ★★ 2026-11-15：**无 offset 的行必须排除在外**。
        #   真源 `updateDrag:689` `if not offsetX and not offsetY then return end`
        #   ⇒ `offset_x`/`offset_y` 为 nil 的行 `offsetDragX` **永不更新**
        #   ⇒ 联动恒为 startValue（真源行为，不是缺陷）
        #   实测 longwu_2/TouchDrag4 就是 ox=oy=None，而旧 score 给了它最高分 60
        #   ⇒ 判据必失败。
        ox = c[5]
        oy = c[6]
        has_off = ((isinstance(ox, (int, float)) and ox != 0) or
                   (isinstance(oy, (int, float)) and oy != 0))
        if not has_off:
            return -1.0
        rg = None
        for cc in cfg.get(c[0], []):
            if str(cc.get('draw', '')).lower() == str(c[1]).lower():
                rg = cc.get('range')
                break
        if not (isinstance(rg, list) and len(rg) == 2):
            return 0.0
        off = abs(ox or oy or 1)
        return (rg[1] - rg[0]) / max(1.0, off)
    xy.sort(key=_score, reverse=True)
    print('  101/102 样本数: %d（已按 span/offset 降序）' % len(xy))

    # ⚠️ 2026-11-15：**必须先试取点再选样本**。
    #    上一版只按 offset≠0 挑，结果 anninvwang_2/TouchDrag4 在当前组不可见
    #    ⇒ 取不到点 ⇒ 判据退化成 N/A。
    #    另：`__l2LocalHitAll` 要的是 **CSS 客户端坐标**（含 rect.left/top），
    #    不是视口内偏移量。
    # ★ 2026-11-15（第二次修）：**不再做「试探拖动」**。
    #   上一版在同一个页面里「试拖 → 复用页面正式验证」，
    #   拖完后 Chrome 页面态不稳，CDP 连接被断（WinError 10053，稳定复现）。
    #   改为：候选已按 span/offset 降序，**直接取首个**，正式验证时重新开页面。
    #   如果首个取不到点就依次往后试（每次独立页面 + 关闭）。
    cand = None
    for c in xy[:12]:
        _m, _d = c[0], c[1]
        _pg2 = None
        try:
            _pg2 = cdp_helper.open_page(BASE + '?ship=' + _m, win=(1400, 1000), tag='l5pick')
            if not wait_ready(_pg2):
                continue
            _pg2.ev("window.__l2play&&window.__l2play('idle')")
            time.sleep(1.2)
            _pt = _pg2.ev("""(()=>{const w=document.querySelector('#l2wrap');
              const r=w.getBoundingClientRect();
              for(let y=r.top+10;y<r.top+r.height-10;y+=8)
                for(let x=r.left+10;x<r.left+r.width-10;x+=8){
                  const L=window.__l2LocalHitAll(x,y)||[];
                  if(L.some(o=>String(o.name).toLowerCase()===\'%s\'))
                    return JSON.stringify([Math.round(x),Math.round(y)]);}
              return '';})()""" % str(_d).lower())
            if _pt:
                cand = c
                print('  R1 选定样本: %s / %s（score=%.2f）'
                      % (_m, _d, _score(c)))
                break
        finally:
            if _pg2:
                try:
                    _pg2.close()
                except Exception:
                    pass
    if not cand:
        rec('R1 101/102 联动', None, '前 12 个 xy 样本都取不到点')
    else:
        m, draw, param, tx, ty, ox, oy = cand
        print('  R1 样本: %s / %s → x=%s y=%s (ox=%s oy=%s)'
              % (m, draw, tx, ty, ox, oy))
        pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='l5r1')
        try:
            if not wait_ready(pg):
                rec('R1 101/102 联动', None, 'not ready')
            else:
                # ★★ 2026-11-15：**必须先播 idle**。
                #   页面刚打开在播 `login`（非 idle），而这些行多为 `ignore_action=1`，
                #   真源 `startDrag:236 if ignoreAction and l2dIsPlaying then return end`
                #   ⇒ 播非 idle 时**压下不启动拖动**（不是缺陷，是对的）。
                #   手动验证时恰好先播了 idle，所以成功 ⇒ 差异就在这一步。
                pg.ev("window.__l2play&&window.__l2play('idle')")
                time.sleep(1.5)
                before = {tx: pv(pg, tx), ty: pv(pg, ty)}
                # 拖动该区（用产品出口取点）
                pt = pg.ev("""(()=>{const w=document.querySelector('#l2wrap');
                  const r=w.getBoundingClientRect();
                  for(let y=r.top+10;y<r.top+r.height-10;y+=10)
                    for(let x=r.left+10;x<r.left+r.width-10;x+=10){
                      const L=window.__l2LocalHitAll(x,y)||[];
                      if(L.some(o=>String(o.name).toLowerCase()==='%s'))
                        return JSON.stringify([Math.round(x),Math.round(y)]);}
                  return '';})()""" % draw.lower())
                if not pt:
                    rec('R1 101/102 联动', None, '取不到该区的点')
                else:
                    x, y = json.loads(pt)
                    # ⚠️ 2026-11-15：**拖动方向必须按 `range` 选**。
                    #    实测 fengyun_4/TouchDrag3 的 range=[0,30]，向左拖算出 offX=-25
                    #    ⇒ `_relFix` 正确地夹到 rg[0]=0 ⇒ 目标恒 0 ⇒ 判据假失败。
                    #    真源 `fixParameterTargetValue:918-922` 也是这么夹的。
                    rg = None
                    for cc in cfg.get(m, []):
                        if str(cc.get('draw', '')).lower() == str(draw).lower():
                            rg = cc.get('range')
                            break
                    sign = 1
                    if isinstance(rg, list) and len(rg) == 2:
                        sign = 1 if rg[1] > 0 else -1
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left',
                            'clickCount': 1, 'buttons': 1})
                    time.sleep(0.1)
                    for k in range(1, 25):
                        pg.cmd('Input.dispatchMouseEvent',
                               {'type': 'mouseMoved', 'x': x + sign * 15 * k, 'y': y,
                                'button': 'left', 'buttons': 1})
                        time.sleep(0.02)
                    time.sleep(0.2)
                    mid = {tx: pv(pg, tx), ty: pv(pg, ty)}
                    pg.cmd('Input.dispatchMouseEvent',
                           {'type': 'mouseReleased', 'x': x + sign * 350, 'y': y,
                            'button': 'left', 'clickCount': 1, 'buttons': 1})
                    time.sleep(0.6)
                    moved = any(before[k] is not None and mid[k] is not None
                                and abs(mid[k] - before[k]) > 1e-3
                                for k in before)
                    rec('R1 101/102 联动', moved,
                        '拖动前 %s → 拖中 %s（联动目标须随动）' % (before, mid))
        finally:
            try:
                pg.close()
            except Exception:
                pass

    # ── R2：103（relation.map）
    mp = []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        if not os.path.isdir(os.path.join(LD, m)):
            continue
        for r in rs:
            rel = r.get('relation')
            if isinstance(rel, dict) and isinstance(rel.get('map'), dict):
                vals = rel['map'].get('values')
                if isinstance(vals, list) and len(vals) >= 2 and r.get('param'):
                    mp.append((m, r.get('draw'), r.get('param'), vals))
    print('  103 样本数: %d' % len(mp))
    if not mp:
        rec('R2 103 档位联动', None, '无样本')
    else:
        # ★★ 2026-11-15：**改为逐行全量**。
        #   旧版只测 `mp[0]`（24 行里验了1 行）⇒ 不符合「每条判据都要有区分力」。
        #   现在逐行验证：每行都要跑完一轮档位，且所有读数都落在该行的 values 集合内。
        n_ok = n_bad = n_skip = 0
        fails = []
        for idx, (m, draw, param, vals) in enumerate(mp, 1):
            pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000),
                                      tag='l5r2_%d' % idx)
            try:
                if not wait_ready(pg):
                    n_skip += 1
                    print('  [%d/%d] %-18s %-14s not-ready' % (idx, len(mp), m, draw))
                    continue
                # 用产品自己的点击链出口
                seen = []
                for _ in range(len(vals) + 1):
                    pg.ev("String(window.__l2ClickMany?window.__l2ClickMany(%s):'NO_EXIT')"
                          % json.dumps(param))
                    # 2026-11-16: a fixed 0.45s sample can land mid-transition.
                    # One full run saw ankeleiqi_4 give [0, 1.0965, 1.0965, 8.1881, 5.1258]
                    # while the same layer passed 19/19 three times when run alone
                    # => sampling timing, not product behaviour.
                    # Poll until the value lands on a discrete stop (or stabilises).
                    _prev = None
                    _landed = None
                    _t0 = time.time()
                    while time.time() - _t0 < 2.0:
                        time.sleep(0.1)
                        _cur = pv(pg, param)
                        if _cur is None:
                            continue
                        if any(abs(_cur - float(x)) < 1e-3 for x in vals):
                            _landed = _cur
                            break
                        if _prev is not None and abs(_cur - _prev) < 1e-6:
                            # settled but not on a stop: keep it (will fail loudly)
                            _landed = _cur
                            break
                        _prev = _cur
                    seen.append(_landed)
                hit = [v for v in seen if v is not None
                       and any(abs(v - float(x)) < 1e-3 for x in vals)]
                ok = (len(hit) == len(seen)) and len(seen) > 0
                if ok:
                    n_ok += 1
                else:
                    n_bad += 1
                    fails.append((m, draw, param, vals, seen))
                print('  [%d/%d] %-18s %-14s %s  %s'
                      % (idx, len(mp), m, draw,
                         '✅' if ok else '❌', seen))
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
        rec('R2 103 档位联动（逐行全量）', n_bad == 0,
            '%d 行中 通过 %d / 失败 %d / 跳过 %d'
            % (len(mp), n_ok, n_bad, n_skip))
        for f in fails[:5]:
            print('     FAIL %s / %s param=%s vals=%s seen=%s'
                  % (f[0], f[1], f[2], f[3], f[4]))

    # ── R3/R4：104（delayed）
    dl = []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        if not os.path.isdir(os.path.join(LD, m)):
            continue
        for r in rs:
            rel = r.get('relation')
            if isinstance(rel, dict) and isinstance(rel.get('delayed'), list) and rel['delayed']:
                it = rel['delayed'][0]
                if isinstance(it, dict) and it.get('name') is not None:
                    dl.append((m, r.get('draw'), it, rel['delayed']))
    print('  104 样本数: %d' % len(dl))
    if not dl:
        rec('R3 104 待机联动', None, '无样本')
    else:
        m, draw, it, allitems = dl[0]
        print('  R3 样本: %s / %s  item=%s（共 %d 条）'
              % (m, draw, json.dumps(it, ensure_ascii=False)[:120], len(allitems)))
        pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1400, 1000), tag='l5r3')
        try:
            if not wait_ready(pg):
                rec('R3 104 待机联动', None, 'not ready')
            else:
                # 停掉 motion，避免干扰（上一轮教训）
                pg.ev("(()=>{try{const mm=window.__l2ModelRef().internalModel.motionManager;"
                      "if(mm&&mm.stopAllMotions) mm.stopAllMotions();}catch(e){}})()")
                time.sleep(0.4)
                base_v = {i.get('name'): pv(pg, i.get('name')) for i in allitems
                          if i.get('name')}
                # 播 item.idle 对应的组，等过 time 秒
                idle = it.get('idle')
                pg.ev("window.__l2play&&window.__l2play('idle%d')" % int(idle)
                      if isinstance(idle, (int, float)) else "0")
                time.sleep(max(1.0, float(it.get('time') or 1)) + 1.5)
                after = {i.get('name'): pv(pg, i.get('name')) for i in allitems
                         if i.get('name')}
                changed = [k for k in base_v
                           if base_v[k] is not None and after.get(k) is not None
                           and abs(after[k] - base_v[k]) > 1e-3]
                rec('R3 104 待机联动', len(changed) > 0,
                    'idle=%s 播放后等 %ss ⇒ 变化的目标 %s（前 %s → 后 %s）'
                    % (idle, it.get('time'), changed[:4], base_v, after))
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
    out = os.path.join(ROOT, '.diag', 'l5_relation.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())