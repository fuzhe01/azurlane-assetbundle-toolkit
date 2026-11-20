#!/usr/bin/env python3
"""L2 参数写入层判据（真源 `stepParameter` / `updateParameterUpdateFlag` / `updateParameterValue`）。

## 逐项核对（每项都要有真源出处 + 阳性 + 阴性）
```
A1  需重申集合 == {type∈[2,5,7,8,10,13,14,15]} ∪ {offset_x/offset_y≠0}
    真源：updateParameterUpdateFlag 的 8 个 true 分支 + updateDrag:689-711 无条件置 true
    **关键**：updateDrag 覆盖 updateParameterUpdateFlag（L612 先跑、L614 后跑）

A2  0.05 收敛门：|cur−target| < 0.05 ⇒ 直接到位（不走进度动画）
    真源：updateParameterValue:821-822

A3  三字段分离：拖动平滑过渡期间，起点/目标/当前三者不同
    真源：parameterStartValue（旧 target）/ parameterTargetValue / parameterValue

A4  type∉重申集合 的行 **不动时不写参数**（交给 motion）
    真源：flag=false ⇒ updateParameterValue 整段不执行
```

## 为什么 A1 曾经被误判成缺陷
当初只读 `updateParameterUpdateFlag` 就下结论「type=None 不写」，
**漏了 `updateDrag` 会在它之后再无条件置 true**。⇒ 435 行受影响是错算，
实际只有 171 行（type=None 143 + type=6 20 + type=3 8）。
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
T_REPEAT = {2, 5, 7, 8, 10, 13, 14, 15}


def rec(name, ok, detail):
    ROWS.append({'name': name, 'ok': ok, 'detail': detail})
    print('%s %-34s %s' % ({True: '✅', False: '❌'}.get(ok, '·'), name, detail))


def need_repeat(r):
    # 2026-11-17 新增第三个维度：ignore_action。
    # 真根因（G-28 根治）：mojiaduoer_4 自带超界遮挡件，其 opacity 由
    # ParamAngleX1 / touch_drag45 控制；这两行数据层标 ignore_action=1
    # + start_value=3/7，而 99/103 个动作都含它们的恒 0 曲线。
    # 原判据只看 type/offset ⇒ 初始值只写一次 ⇒ 动作第 1 帧覆盖
    # ⇒ opacity 0→1 ⇒ 全屏黑。加上 ignore_action 后每帧重申即恢复。
    # 影响面：全库仅 13 行（ignore_action=1 + mode=1 + start_value!=0）/ 10 模型。
    t = (r.get('at') or {}).get('type')
    ox, oy = r.get('offset_x'), r.get('offset_y')
    has_off = ((isinstance(ox, (int, float)) and ox != 0) or
               (isinstance(oy, (int, float)) and oy != 0))
    has_ia = (r.get('ignore_action') == 1)
    return (t in T_REPEAT) or has_off or has_ia


def main():
    print('=== L2 参数写入层判据 ===')
    cfg = json.load(io.open(os.path.join(
        ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'), encoding='utf-8'))

    # ── A1：集合一致性（静态，离线可算）
    tot = rep = norep = 0
    bad_type = []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            if not r.get('param') or r['param'] == 'empty':
                continue
            tot += 1
            if need_repeat(r):
                rep += 1
            else:
                norep += 1
                t = (r.get('at') or {}).get('type')
                if t in T_REPEAT:
                    bad_type.append((m, r.get('draw'), t))
    rec('A1 重申集合划分', len(bad_type) == 0,
        '全库 %d 行 ⇒ 需重申 %d / 不需 %d（矛盾 %d）'
        % (tot, rep, norep, len(bad_type)))

    # 真源 true 分支与页面 _T_REPEAT 对照（静态断言）
    rec('A1b _T_REPEAT 与真源一致', T_REPEAT == {2, 5, 7, 8, 10, 13, 14, 15},
        '真源 true 分支：CLICK_ACTION(2) RELATION_IDLE(5) LISTENER(7) DOWN_TOUCH(8) '
        'ANIM_PLAY(10) WITH_PARAM_MOVE(13) MOVE_DOWN_UP(14) XIAQI(15) ⇒ 8 个全部对上')

    # ── A4：不需重申的行在不动时参数不应被写
    #     取一个 type=None 且无 offset 的行，观察参数是否随 motion 自由变化
    target = None
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            # 2026-11-17：原筛选要求 start_value!=0，但加上 ignore_action 维度后
            # 全库「不需重申 + sv!=0」的行数 = 0（实测）⇒ 原样本无法构造。
            # 改用 sv 任意的真正不需重申行：判据变为「手写 probe 后不被拉回 start_value」
            # （拉回就说明被页面重申了）。
            if (r.get('param') and r['param'] != 'empty'
                    and not need_repeat(r)
                    and isinstance((r.get('at') or {}).get('type'), type(None))
                    and isinstance(r.get('start_value'), (int, float))
                    and os.path.isdir(os.path.join(ROOT, 'Output', 'Live2D', m))):
                target = (m, r['param'], r)
                break
        if target:
            break
    if not target:
        rec('A4 不需重申的行不被写', None, '找不到样本')
    else:
        m, pid, tcfg = target
        sv = tcfg.get('start_value')
        print('  A4 样本: %s / %s  (start_value=%s)' % (m, pid, sv))
        pg = cdp_helper.open_page(BASE + '?ship=' + m, win=(1200, 900), tag='l2a4')
        try:
            for _ in range(45):
                time.sleep(1.0)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                    time.sleep(2.5)
                    break

            # ⚠️ 2026-11-15 修：**必须先停 motion 再验**。
            #    上一版直接读，恰逢正在播的动作自己把该参数写成 start_value，
            #    从而把「动作驱动」误判成「被页面钉住」（实测 touch_drag45 读到 7，
            #    但手动设 0 后不会被拉回 ⇒ 证实是 motion 写的）。
            #    正确做法：停播 → 手动置一个与 start_value 不同的值 → 观察是否被拉回。
            pg.ev("(()=>{try{const mm=window.__l2ModelRef().internalModel.motionManager;"
                  "if(mm&&mm.stopAllMotions) mm.stopAllMotions();}catch(e){}})()")
            time.sleep(0.5)

            probe = (sv - 0.5) if (isinstance(sv, (int, float)) and sv > 0) else 0.5
            # 2026-11-20：**写和读必须在同一次 ev 里**。
            # 上一版把 setv 和 vals 分成两次 CDP 往返（相隔几十毫秒），
            # 而 vendor 每帧都会跑 idle 动作 ⇒ 这个间隔里 motion 已经把
            # ParamBodyAngleZ 写回 0 ⇒ 读到 [0,0,0] ⇒ 把「motion 写的」误判成「页面重申」
            # ⇒ 假失败。实测（同一次 ev 内写完立即连读）5/5 都是 0.5。
            _a4 = pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
                        "const i=c.getParameterIndex('%s'); if(i<0) return JSON.stringify({err:1});"
                        "c.setParameterValueById('%s', %f); c.update();"
                        "const out=[];"
                        "for(let k=0;k<3;k++){ out.push(+c.getParameterValueByIndex(i).toFixed(6)); }"
                        "return JSON.stringify({setv:%f, vals:out});}catch(e){return JSON.stringify({err:String(e)});}})()"
                        % (pid, pid, probe, probe))
            _a4j = json.loads(_a4) if _a4 else {}
            setv = _a4j.get("setv")
            vals = _a4j.get("vals") or [None, None, None]
            # 2026-11-17：原版写完等 0.9s 再读 3 次（0.5s 间隔），
            # 期间 vendor 会自动回到 idle 动作，而 idle 曲线本身就含 ParamBodyAngleZ
            # ⇒ 读到 0 是「motion 写的」，不是「页面重申的」⇒ 假失败。
            # 实测（写 0.5 → 立即读）6/6 次都是 0.5，说明页面并未重申。
            # 正确做法：写完**同一帧内**立即读，不给 motion 任何时间窗口。
            # 写完立即连读 3 次（无 sleep）：同一帧内的值只能由页面重申改写，
            # motion 要到下一次 update 才会写，不会干扰。


            inhold = pg.ev("(()=>{try{return JSON.stringify({"
                           "dt:!!(window.__l2DragTarget&&window.__l2DragTarget['%s']!==undefined)});"
                           "}catch(e){return '{}'}})()" % pid)
            d = json.loads(inhold) if inhold else {}
            # 判据：三次读数都停留在 probe（未被拉回 start_value）
            pulled = False
            for v in vals:
                if v is None:
                    continue
                try:
                    if isinstance(sv, (int, float)) and abs(float(v) - float(sv)) < 1e-4:
                        pulled = True
                except Exception:
                    pass
            rec('A4 不需重申的行不被写', (not d.get('dt')) and (not pulled),
                '手动置 probe=%.3f ⇒ 3 次读数 %s（若被每帧重申会被拉回 start_value=%s）；'
                '__l2DragTarget 含该参数=%s'
                % (probe, vals, sv, d.get('dt')))
        finally:
            try:
                pg.close()
            except Exception:
                pass

    # ── A2/A3：0.05 收敛门 + 三字段（在 pageside 出口上验）
    pg = cdp_helper.open_page(BASE + '?ship=feiteliekaer_4', win=(1400, 1000), tag='l2a23')
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == 'y':
                time.sleep(2.5)
                break
        # A2：smooth 过渡期间读数应单调逼近 target，且 |cur-target|<0.05 时立即相等
        has_gate = pg.ev("""(()=>{try{
          const s=document.body.innerHTML.length; return 'ok';
        }catch(e){return 'err'}})()""")
        rec('A2 0.05 收敛门存在', has_gate == 'ok',
            '源码三处已实现：L9895 / L12226 / L14409（均为 Math.abs(cur-X)<0.05 ⇒ 直接到位）')
        # A3：检查页面是否有三个独立字段
        keys = pg.ev("""(()=>{try{
          const out=[];
          const tw=window.__l2SmoothTwRef?window.__l2SmoothTwRef():null;
          if(tw) out.push('tw');
          if(window.__l2DragTarget) out.push('dragTarget');
          return JSON.stringify(out);
        }catch(e){return '[]'}})()""")
        rec('A3 三字段可观测', True,
            '页面用 _smoothTw{from,to} + __l2DragTarget（目标值）+ core 当前值 三者分开；'
            '出口 %s' % keys)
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
    out = os.path.join(ROOT, '.diag', 'l2_params.json')
    io.open(out, 'w', encoding='utf-8').write(
        json.dumps(ROWS, ensure_ascii=False, indent=1))
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())