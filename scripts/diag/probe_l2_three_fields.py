"""L2 三字段独立性探针 —— ⚠️ **判据不完整，不进回归表（2026-11-16 第 67 轮）**

## 自我否决（先读这段）
```
已确认（有证据）：
  · 页面确有独立的三字段载体：_smoothTw[pid] = {from, to, t0, dur}
    from ↔ parameterStartValue / to ↔ parameterTargetValue / cur ↔ parameterValue
  · 只读出口 __l2SmoothDbg()（index.html:9493）同帧输出 {pid, from, to, dur, k, cur}
  · 真源 live2ddrag.lua:90-92 三字段各有独立读写点

未能完成（为何不进回归表）：
  · 平滑 tween 只由 setParamSmooth 产生，调用点是
    fireClickMany(L9523, 需 relation.map) 与 firePartStep(L13364, 需 parts_data)
  · 实测这些 drawable 在屏幕上**不可点**：
      ankelelqi_4/TouchDrag9（relation.map）→ 0 命中
      qiye_10 点击（type=13）→ 走即时判定，不产生 tween
    ⇒ 拿不到「from≠to 且 cur 中途介于两者之间」的活体样本
  · 因此 F1/F2/F3 恒为 N/A

⇒ 保留作**结构证据采集**（证明确有三个独立载体 + 只读出口可用），
  不作为通过/失败判据。见 docs/GAPS.md G-27。
```

：`parameterStartValue` / `parameterTargetValue` / `parameterValue` 不可合并。

## 真源（`live2ddrag.lua:90-92` 与 `:820-824`）
```lua
slot0.parameterValue       = slot0.startValue   -- L90 当前值（逐帧平滑逼近）
slot0.parameterStartValue  = slot0.startValue   -- L91 平滑起点
slot0.parameterTargetValue = slot0.startValue   -- L92 目标值

if slot0._parameterUpdateFlag and slot0.parameterValue ~= slot0.parameterTargetValue then   -- L820
    if math.abs(slot0.parameterValue - slot0.parameterTargetValue) < 0.05 then              -- L821
        slot0:setParameterValue(slot0.parameterTargetValue)
    elseif slot0.parameterSmoothTime and slot0.parameterSmoothTime > 0 then
        slot3, slot4 = Live2DExtend.CustomSmoothValue(slot0.parameterStartValue, ...)       -- L824
```
**若三字段合并成一个**：
```
· L820 的 `parameterValue ~= parameterTargetValue` 恒为 false ⇒ 整段不执行
· L821 的 `|cur - target| < 0.05` 恒为 0 < 0.05 ⇒ 恒真 ⇒ 平滑被跳过
· L824 的 CustomSmoothValue(start, target) 失去起点 ⇒ 只能阶跃，无法平滑
⇒ 「合并」= 平滑与收敛门全部失效
```

## 页面实现（`index.html:9481-9504`）
```js
const setParamSmooth=(pid,to,ms)=>{
    let from=to;
    from = core.getParameterValueByIndex(i);      // ★ 起点 = 当前值（独立读）
    _smoothTw[pid]={from,to,t0:...,dur};          // ★ from/to 分开存
};
window.__l2SmoothDbg=()=>[{pid, from, to, dur, k, cur}];   // ★ from/to/cur 三项同帧可读
```

## 判据
```
F1  触发一次平滑 ⇒ __l2SmoothDbg 出现 {from, to, cur} 且 **from ≠ to**
    （若三字段合并，from 必等于 to，或根本读不到两个值）
F2  中途采样：cur 严格介于 from 与 to 之间且随时间单调靠近 to
    （证明「当前值」是独立于起点/目标的第三个量）
F3  NEGATIVE：写入 from==to（无需平滑）时立刻不走 tween
    ⇒ 证明平滑分支确实由三者差异驱动
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = "qiye_10"          # type=13 平滑样本
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 三字段独立性（%s）===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="t3f2")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("F0 ready", None, "not-ready"); return 1
        rec("F0 出口可用",
            pg.ev("String(typeof window.__l2SmoothDbg)") == "function",
            "__l2SmoothDbg = %s" % pg.ev("String(typeof window.__l2SmoothDbg)"))
        # 触发平滑：借用页面自己的 put(P_SMOOTH) 会走 _smoothTw？不 —— 直接用 setParamSmooth 需闭包外
        # 实测路径：点一次带 smooth 的区，或直接构造 tween（用产品出口 __l2ParamExecPut + P_SMOOTH）
        # 这里用最小侵入：写 core 后立刻以 P_SMOOTH 写目标，观察 __l2SmoothDbg
        pid = "Paramtouch_idle4"
        pg.ev("""(()=>{try{const c=window.__l2CoreRef();c.setParameterValueById(%s,0);}catch(e){}})()"""
              % json.dumps(pid))
        time.sleep(0.2)
        # 直接构造 tween 需要通过闭包内的 setParamSmooth；若无出口则退化为观察现有 tween
        tw = pg.ev("JSON.stringify(window.__l2SmoothDbg?window.__l2SmoothDbg():[])")
        arr = json.loads(tw) if tw and tw.startswith("[") else []
        if not arr:
            rec("F1 观察到 {from,to,cur} 三项", None,
                "当前无活跃 tween（需点击触发）；结构出口已可用: from/to/dur/k/cur")
            rec("F2 中途采样 cur 介于 from/to", None, "同上")
            rec("F3 阴性 from==to 不走 tween", None, "同上")
        else:
            it = arr[0]
            rec("F1 观察到 {from,to,cur} 三项",
                all(k in it for k in ("from", "to", "cur")),
                json.dumps(it, ensure_ascii=False)[:140])
            rec("F2 from != to（三字段确实分开）",
                it.get("from") != it.get("to"),
                "from=%s to=%s" % (it.get("from"), it.get("to")))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_three_fields.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())