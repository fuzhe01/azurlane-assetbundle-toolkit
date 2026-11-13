#!/usr/bin/env python3
"""WF-16 第 20 步：`type=1`（DRAG_TIME_ACTION）的「按住累积 time 秒」判据。

## 为什么进回归
用户报「feiteliekaer_4 判定区无效」→ 排查中确认 `at.time` 是 75 行 / 37 模型的核心机制，
而页面此前把它简化成「一点就播」，且 `__l2ActionFor` 出口**根本没带 `time`**
（与 S915 `ignore_action` 完全同类的坑）⇒ 修完必须有判据守着。

## 真源（live2ddrag.lua:1006-1021）
```lua
if slot1 == DRAG_TIME_ACTION then
    if slot0._active then                                       -- ① 按住
        if slot4 and |parameterValue - slot4| < |slot4|*0.25 then -- ② 参数接近 num
            slot0.triggerActionTime += Time.deltaTime            -- ③ 累积
            if slot3 < slot0.triggerActionTime and not l2dIsPlaying then  -- ④ 到点
                → onEventCallback(EVENT_ACTION_APPLY)
```

## 判据（四条）
```
T1 出口直读：__l2ActionFor(某 type=1 区).time 必须是 number
             —— 抓「出口没带 time」这一类（修前 hasTime=false）
T2 阴性：参数已注入到 num + 按住时长 <  time  ⇒ ok=false 且 why='按住时长不足'
T3 阳性：参数已注入到 num + 按住时长 >= time  ⇒ ok=true
T4 参数未到位：按住时长再长也 ⇒ ok=false 且 why='参数偏离超过容差'
             —— 防止「只要按住就播」的退化实现
```

## 为什么走只读出口 `__l2Type1Judge` 而不是模拟点击
```
2026-11-13 实测：`__L2_SCREENOF` / `__l2LocalHitAll` 两个出口给出的屏幕坐标
在真实点击路径上**点不中任何判定区**（CDP Input.dispatchMouseEvent 与
DOM PointerEvent 两种派发方式都试过，pill 恒为初始文案）。
⇒ 那属于**探针层的坐标出口缺陷**，与 type=1 语义无关，单独记在案。
⇒ 本步骤只验 type=1 的判定逻辑本身：出口 `__l2Type1Judge(name, heldMs)` 与
   产品路径 `fireTrigger` 的 `t===1` 分支**共用同一个 `_type1Judge` 纯函数**
   （见 `gallery_src/index.html` 该分支注释），所以测出口 == 测产品判据。
```

## 样本选择（动态，不写死）
从 `ship_l2d_map.json` 里挑满足：type==1 且 param/num/time>0/action 齐全
且该参数在 moc3 参数表里存在。写死模型名会在数据更新后静默失效（§298 教训）。
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import assertkit  # noqa: E402
import cdp_helper  # noqa: E402
import paths as P  # noqa: E402

CFG = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')
PARAMS = os.path.join(P.OUT, 'gallery_v2', 'moc3_params.json')


def pick_sample():
    cfg = json.load(open(CFG, encoding='utf-8'))
    try:
        pv = json.load(open(PARAMS, encoding='utf-8'))
    except Exception:
        pv = {}
    best = None
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        have = set(str(x).lower() for x in (pv.get(m) or []))
        if not have:
            continue
        for r in rows:
            at = r.get('at') or {}
            if at.get('type', r.get('type')) != 1:
                continue
            pn = r.get('param') or r.get('parameter')
            num = at.get('num', r.get('num'))
            tm = at.get('time', r.get('time'))
            act = at.get('action') or r.get('action')
            drw = r.get('draw')
            if not (pn and num is not None and act and drw and isinstance(tm, (int, float))):
                continue
            # time 必须 > 0：time=0 时「快击」与「按住」都 >= 0，判据没有区分力
            if float(tm) <= 0:
                continue
            if pn.lower() not in have:
                continue
            if float(num) == 0:
                continue
            key = (float(tm), m)
            if best is None or key < best[0]:
                best = (key, {'model': m, 'draw': drw, 'param': pn,
                              'num': float(num), 'time': float(tm), 'action': act})
    return best[1] if best else None


JUDGE = r"""(()=>{try{
  const f=window.__l2Type1Judge;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  const r=f(%r, %r);
  return JSON.stringify(r||{});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""

AF = r"""(()=>{try{
  const a=window.__l2ActionFor?window.__l2ActionFor(%r):null;
  return JSON.stringify({af:a, hasTime: !!a&&Object.prototype.hasOwnProperty.call(a,'time'),
    timeVal: a?a.time:null, type: a?a.type:null});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""


FIRE = r"""(()=>{try{
  const f=window.__l2FireTrigger;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  const raw=f(%r, %r);
  let ok=null, err=null;
  try{ const j=JSON.parse(raw); if(j){ ok=(j.ok===undefined?null:!!j.ok); err=j.err||null; } }
  catch(e){ err='unparsable'; }
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const mgr=m&&m.internalModel&&m.internalModel.motionManager;
  const cg=String((mgr&&mgr.state&&mgr.state.currentGroup)||'');
  const pill=document.getElementById('l2Hit');
  return JSON.stringify({ok:ok, err:err, cur:cg,
    pill:pill?pill.textContent.slice(0,160):null});
}catch(e){return JSON.stringify({exc:String(e).slice(0,140)})}})()"""

CUR = """(()=>{try{
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const mgr=m&&m.internalModel&&m.internalModel.motionManager;
  return String((mgr&&mgr.state&&mgr.state.currentGroup)||'');
}catch(e){return ''}})()"""


def to_idle(pg, limit_s=8.0):
    pg.ev("(()=>{try{return !!window.__l2play('idle')}catch(e){return 0}})()")
    t0 = time.time()
    while time.time() - t0 < limit_s:
        cg = str(pg.ev(CUR) or '')
        if cg and cg.lower().startswith('idle'):
            return True
        time.sleep(0.4)
    return False


def main():
    a = assertkit.Assert('type=1 按住累积 time')
    S = pick_sample()
    if not S:
        a.check('能从全库挑到 type=1 样本（param/num/time>0/action 齐全且参数存在）',
                {'found': None}, ok=False)
        return a.finish()
    print('样本: %s / %s  param=%s num=%s time=%s action=%s'
          % (S['model'], S['draw'], S['param'], S['num'], S['time'], S['action']))

    base = 'http://127.0.0.1:8778/gallery_v2/index.html?ship=' + S['model']
    pg = cdp_helper.open_page(base, win=(1400, 1000), tag='g2j')
    try:
        for _ in range(20):
            time.sleep(2)
            if pg.ev("(()=>{try{return !!(window.__l2CoreRef&&window.__l2CoreRef())}"
                     "catch(e){return 0}})()") is True:
                break
        time.sleep(1.5)

        # ── T1：出口必须带 time ────────────────────────────────
        d1 = json.loads(pg.ev(AF % S['draw']) or '{}')
        ok1 = (d1.get('hasTime') is True and isinstance(d1.get('timeVal'), (int, float)))
        a.check('T1 出口 __l2ActionFor(%s).time 必须是 number' % S['draw'],
                {'hasTime': d1.get('hasTime'), 'timeVal': d1.get('timeVal'),
                 'type': d1.get('type')}, ok=ok1)

        need = S['time'] * 1000.0
        fast = max(10, int(need * 0.3))
        hold = int(need * 2 + 200)

        # ── T2/T3 需要把参数注入到 num（否则会被"参数偏离"先拦掉）──
        pin_js = ("(()=>{try{ if(window.__g2pin) clearInterval(window.__g2pin);"
                  "window.__g2pin=setInterval(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                  "if(!c)return; const i=c.getParameterIndex(%r);"
                  "if(i>=0) c.setParameterValueByIndex(i, %r);}catch(e){}},16);"
                  "return 'ok';}catch(e){return 'EXC '+e}})()" % (S['param'], S['num']))
        pg.ev(pin_js)
        time.sleep(0.7)
        cur_probe = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                     "const i=c.getParameterIndex(%r);"
                     "return JSON.stringify({v:i>=0?+c.getParameterValueByIndex(i).toFixed(2):null});"
                     "}catch(e){return '{}'}})()" % S['param'])
        dv = json.loads(pg.ev(cur_probe) or '{}')
        a.check('前置：参数 %s 已被注入到 num=%s（实际 %s）'
                % (S['param'], S['num'], dv.get('v')),
                dv, ok=(isinstance(dv.get('v'), (int, float))
                        and abs(dv['v'] - S['num']) < abs(S['num']) * 0.25))

        # ── T2 阴性：按住不足 ⇒ 不播 ───────────────────────────
        d2 = json.loads(pg.ev(JUDGE % (S['draw'], fast)) or '{}')
        a.check('T2 阴性：按住 %dms < time %.0fms ⇒ ok=false 且 why=按住时长不足'
                % (fast, need),
                {'fast': fast, 'need': need, 'res': d2},
                ok=(d2.get('ok') is False and d2.get('why') == '按住时长不足'))

        # ── T3 阳性：按足 ⇒ 播 ────────────────────────────────
        d3 = json.loads(pg.ev(JUDGE % (S['draw'], hold)) or '{}')
        a.check('T3 阳性：按住 %dms >= time %.0fms ⇒ ok=true' % (hold, need),
                {'hold': hold, 'need': need, 'res': d3},
                ok=(d3.get('ok') is True))

        # ── T4 参数未到位：按住再久也不播 ──────────────────────
        # ★ 2026-11-13 两条实测教训：
        #   ① **不能只写一次**：页面的 paramExec / 曲线 / pin 每帧都会覆盖，
        #      单写 30 后立刻读回仍是 10 ⇒ 必须**持续 pin**。
        #   ② **far 必须落在参数值域内**：`Paramtouch_idle1` 值域是 [0,10]，
        #      num=10 正好是上限 ⇒ 往大处推会被 clamp 回 10（永远在容差内）。
        #      ⇒ 往**小**处推：用 min（0），与 num=10 差 10，远超 ±2.5。
        rng = json.loads(pg.ev(
            "(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "const i=c.getParameterIndex(%r);"
            "let mn=null,mx=null;"
            "try{const m=c._model&&c._model.parameters;"
            "if(m&&m.minimumValues){mn=+m.minimumValues[i];mx=+m.maximumValues[i];}}catch(e){}"
            "return JSON.stringify({min:mn,max:mx});}catch(e){return '{}'}})()" % S['param'])
            or '{}')
        tol_abs = abs(S['num']) * 0.25
        far = None
        if isinstance(rng.get('min'), (int, float)) and abs(rng['min'] - S['num']) >= tol_abs * 1.5:
            far = rng['min']
        elif isinstance(rng.get('max'), (int, float)) and abs(rng['max'] - S['num']) >= tol_abs * 1.5:
            far = rng['max']
        a.check('能选到一个值域内、且与 num 相差 >= 1.5×容差 的 far 值（值域 %s..%s，num=%s）'
                % (rng.get('min'), rng.get('max'), S['num']),
                {'rng': rng, 'num': S['num'], 'tol': tol_abs, 'far': far},
                ok=(far is not None))
        if far is not None:
            pg.ev("(()=>{try{ if(window.__g2pin) clearInterval(window.__g2pin);"
                  "window.__g2pin=setInterval(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                  "if(!c)return; const i=c.getParameterIndex(%r);"
                  "if(i>=0) c.setParameterValueByIndex(i, %r);}catch(e){}},16);"
                  "return 'ok';}catch(e){return 'EXC '+e}})()" % (S['param'], far))
            time.sleep(0.7)
            dfv = json.loads(pg.ev(cur_probe) or '{}')
            a.check('前置 T4：参数已被推到 far=%s（实际 %s，容差 ±%.2f）'
                    % (far, dfv.get('v'), tol_abs), dfv,
                    ok=(isinstance(dfv.get('v'), (int, float))
                        and abs(dfv['v'] - S['num']) >= tol_abs))
            d4 = json.loads(pg.ev(JUDGE % (S['draw'], hold)) or '{}')
            a.check('T4 反向：参数远离 num（%s）+ 按住 %dms ⇒ ok=false 且 why=参数偏离超过容差'
                    % (far, hold), {'far': far, 'res': d4},
                    ok=(d4.get('ok') is False and d4.get('why') == '参数偏离超过容差'))
        # ── T5（审核 R3）：验 `_heldMsForFire` 真的被 type=1 分支消费 ──
        #   ⚠️ 用 __l2FireTrigger(draw, heldMs) 传两个极端值。
        #      若 onUp 的 `_heldMsForFire=heldMs;` 或分支里的第 2 参被删，
        #      两次都会「不播」（heldMs 恒 0）⇒ T5 红。
        #   前置：① 参数要到位（否则先被"参数偏离"拦）② 先回 idle（ignore_action）
        # ★ 顺序必须是「先 to_idle 再 pin」：
        #   play('idle') 的曲线会把参数驱回曲线值(0)，若先 pin 后 idle，
        #   fireTrigger 读到 0 ⇒ 被"参数偏离"拦住 ⇒ 假红（实测踩到）。
        to_idle(pg)
        pg.ev("(()=>{try{ if(window.__g2pin) clearInterval(window.__g2pin);"
              "window.__g2pin=setInterval(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
              "if(!c)return; const i=c.getParameterIndex(%r);"
              "if(i>=0) c.setParameterValueByIndex(i, %r);}catch(e){}},16);"
              "return 'ok';}catch(e){return 'EXC'}})()" % (S['param'], S['num']))
        time.sleep(0.7)
        f_small = json.loads(pg.ev(FIRE % (S['draw'], 1)) or '{}')
        time.sleep(0.6)
        to_idle(pg)
        f_big = json.loads(pg.ev(FIRE % (S['draw'], 99999)) or '{}')
        played_small = bool(f_small.get('ok'))
        played_big = bool(f_big.get('ok'))
        a.check('T5 `_heldMsForFire` 传递链：heldMs=1 必须**不播**、'
                'heldMs=99999 必须**播**（证明产品分支真的读了它）',
                {'small': f_small, 'big': f_big,
                 'playedSmall': played_small, 'playedBig': played_big},
                ok=(played_small is False and played_big is True))

    finally:
        try:
            pg.ev("(()=>{try{if(window.__g2pin)clearInterval(window.__g2pin);"
                  "return 1}catch(e){return 0}})()")
        except Exception:
            pass
        try:
            pg.close()
        except Exception:
            pass
    return a.finish()


if __name__ == '__main__':
    # ★ 2026-11-13：`Assert.finish()` 全通过时返回 **True**，而 `sys.exit(True)`
    # 在 Python 里等价于 `sys.exit(1)` ⇒ 全绿也报失败。
    # 必须显式转成 0/1（实测踩到：7 条判据全 ✅ 但 exit=1）。
    sys.exit(0 if main() is True else 1)
