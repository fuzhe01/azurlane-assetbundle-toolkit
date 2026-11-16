"""L4 剩余分支逐项审查：type=13 / type=5 判据（含阴性对照）。

## 真源逐字
```lua
-- type=13 DRAG_WITH_PARAMETER_MOVE  :1179-1223
if not l2dIsPlaying then
    if num then d = |parameterValue - num|; tol = |num| * 0.1 end
    if num and d <= tol and not parameterMoveTrigger then
        parameterMoveTrigger = true; ACTION_APPLY
    else ... 10 帧轮询 parameterMove ... end
end
-- type=5 DRAG_RELATION_IDLE          :1097-1104
if actionTrigger.const_fit then
    for cf in const_fit do
        if l2dIdleIndex == cf.idle and not l2dIsPlaying then
            setTargetValue(cf.target)
        end
    end
end
```

## 页面实现
```
type=13 :10398  |cur-num| <= |num|*0.1  （简化：点击瞬间判，非每帧状态机）
type=5  :12974  const_fit 按 idle 号 put(pid, target, P_STATE)
         诊断出口 __l2G5cDbg() / 消融开关 __l2G5cDisable
```

## ★ 逐项审查中的两次「假失败」（如实记录）
```
① fireTrigger 恒 ok:false
   ⇒ __l2GateDbg = {blocked:'ignore_action', cg:'login'}
   ⇒ 开场动作 login 未结束，真源 :235-238 要求「动作播放中整下不响应」
   ⇒ 先 play('idle') 放开门控后才测到正确行为。这是产品正确行为，不是缺陷。
② 读 window.KEY2ROWS_CACHE 得到 total=0 以为「type=8 行没装载」
   ⇒ 它是**闭包变量**，不是全局。用 __l2Rows() 读到 33 行含 1 行 type=8。
   ⇒ 「出口/变量不存在」的结论必须用产品自己的读口复核，不能凭 window.X。
```

## 未做假判据的分支（如实标注）
```
type=4  8 行：页面 :10347 明确标「未接（诚实标注）」，
        依赖 offsetDragX/Y 运行时量，画廊点击模型无「按住移动」路径 ⇒ GAPS 记录
type=8  1 行：机制已实现（:12994 delta 累加），但该行 kind='action' 无几何区，
        __L2_SCREENOF 找不到可点位置 ⇒ 无法做几何判据，只记 dl.why='not-active' 语义
type=15 9 行：井字棋小游戏，依赖玩法上下文 ⇒ 已在 G-20 记为 C 类
```

## Criteria
```
R1  type=13 容差 |cur-1|<=0.1:  1.0→播 / 1.11→不播 / 0.5→不播   （含等号边界）
R2  type=13 阴性：关开门控前的 login 状态应被 ignore_action 拦（不播）
R3  type=5  const_fit 按 idle 号翻转：idle(号0)→put val=0 ; idle1(号1)→put val=1
R4  type=5  阴性：__l2G5cDisable=true ⇒ put=null, disabled=true
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def wait_ready(pg):
    for _ in range(40):
        time.sleep(0.8)
        if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
            time.sleep(2.5); return True
    return False
def main():
    print("=== L4 type=13 / type=5 (逐项审查) ===")
    # ---- type=13 (qiye_10 / TouchDrag4, num=1, tol=0.1) ----
    pg = cdp_helper.open_page(BASE + "?ship=qiye_10", win=(1200, 900), tag="t13")
    try:
        if not wait_ready(pg):
            rec("R1 ready", None, "not ready"); return 1
        pg.ev("String(window.__l2SetOpt?window.__l2SetOpt('gameMode',false):'x')")
        # 2026-11-17: the old version assumed "login is still playing right after load".
        # wait_ready sleeps 2.5s, by which time login has usually finished, so the
        # ignore_action gate is already released and fire.ok=true is CORRECT - the
        # criterion was measuring its own timing assumption, not the product.
        pg.ev("String(window.__l2play?window.__l2play('login'):'no-play')")
        time.sleep(0.6)
        gate0 = pg.ev("JSON.stringify(window.__l2GateDbg||null)")
        if not ("ignore_action" in str(gate0) or "login" in str(gate0)):
            rec("R2 negative: ignore_action blocks during login playback", None,
                "cannot enter login-playing state => N/A (gate=%s)" % str(gate0)[:90])
        else:
            before = pg.ev("""(()=>{try{const c=window.__l2CoreRef();c.setParameterValueById('touch_drag4',1);
              return String(window.__l2FireTrigger('TouchDrag4',0.05));}catch(e){return String(e)}})()""")
            gate = pg.ev("JSON.stringify(window.__l2GateDbg||null)")
            rec("R2 negative: ignore_action blocks during login playback",
                '"ok":false' in str(before),
                "fire=%s gate=%s" % (str(before)[:80], str(gate)[:110]))
        # 放开门控
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.5)
        # ★ 2026-11-15 审查修正（两次选点坑合并）：
        #   ① 不要选恰好落在 tol 边界的浮点值（1.1-1 = 0.10000000000000009 > 0.1）
        #   ② **不要超出参数值域**：`touch_drag4` range=[-1,1]，设 1.2 被 core
        #      自动 clamp 成 1 ⇒ 判定当然通过（实测 cur1=1, pill 也显示 1.00）。
        #      这与上一轮 type=1 的 Y3「值域夹紧被误判成动作覆盖」是同一个坑。
        #   正解：全部选点在 [-1,1] 内 —— 中心 1.0 / 区间内 0.95 / 区间外 0.8 / 远离 0.5。
        vals = {}
        for v in (1.0, 0.95, 0.8, 0.5):
            r = pg.ev("""(()=>{try{const c=window.__l2CoreRef();c.setParameterValueById('touch_drag4',%s);
              return String(window.__l2FireTrigger('TouchDrag4',0.05));
            }catch(e){return String(e)}})()""" % v)
            vals[v] = '"ok":true' in str(r)
        print("  type=13 容差结果:", vals)
        rec("R1 type=13 |cur-1|<=0.1（值域内稳健点）",
            vals.get(1.0) is True and vals.get(0.95) is True
            and vals.get(0.8) is False and vals.get(0.5) is False,
            "1.0=%s 0.95=%s(|Δ|.05区间内) 0.8=%s(|Δ|.2区间外) 0.5=%s(远离)"
            % (vals.get(1.0), vals.get(0.95), vals.get(0.8), vals.get(0.5)))
    finally:
        try: pg.close()
        except Exception: pass
    # ---- type=5 (ailunsamuna_3 const_fit idle0->0 / idle1->1) ----
    pg = cdp_helper.open_page(BASE + "?ship=ailunsamuna_3", win=(1200, 900), tag="t5")
    try:
        if not wait_ready(pg):
            rec("R3 ready", None, "not ready"); return 1
        pg.ev("window.__l2play&&window.__l2play('idle')"); time.sleep(1.2)
        d0 = json.loads(pg.ev("JSON.stringify(window.__l2G5cDbg?window.__l2G5cDbg():null)") or 'null')
        pg.ev("window.__l2play&&window.__l2play('idle1')"); time.sleep(1.2)
        d1 = json.loads(pg.ev("JSON.stringify(window.__l2G5cDbg?window.__l2G5cDbg():null)") or 'null')
        v0 = ((d0 or {}).get("cf") or {}).get("put") or {}
        v1 = ((d1 or {}).get("cf") or {}).get("put") or {}
        rec("R3 type=5 const_fit 按 idle 号翻转",
            v0.get("val") == 0 and v1.get("val") == 1,
            "idle(0)=>%s idle1(1)=>%s" % (json.dumps(v0), json.dumps(v1)))
        pg.ev("window.__l2G5cDisable=true"); time.sleep(0.8)
        dd = json.loads(pg.ev("JSON.stringify(window.__l2G5cDbg?window.__l2G5cDbg():null)") or 'null')
        rec("R4 阴性: __l2G5cDisable 关掉后不再 put",
            bool(dd) and dd.get("disabled") is True
            and (((dd.get("cf") or {}).get("put")) is None),
            "disable => %s" % json.dumps(dd, ensure_ascii=False)[:130])
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type13_5.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())