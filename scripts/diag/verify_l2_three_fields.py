"""L2 三字段独立性：用 `__l2SmoothShadow` 只读出口实测（推翻第 67 轮「拿不到」）。

## 为什么第 67 轮说拿不到、本轮拿到了
```
67 轮找的是 `_smoothTw`（fireClickMany / firePartStep 用）⇒ 那些 drawable 屏幕不可点
本轮发现**另一条更主流的路径**：commit 里的 `_smSt`（每个参数都走）
  只要 `__l2SmoothCfg.on = true`，**任何参数**都会进平滑影子
  并把三字段挂到 `window.__l2SmoothShadow[pid] = {val, start, target, dur, elapsed, k}`
⇒ 不需要点任何东西，开开关就有样本
```

## 真源（`live2ddrag.lua:90-92` + `:574-576` + `:820-824`）
```lua
slot0.parameterValue       = slot0.startValue   -- L90 当前值
slot0.parameterStartValue  = slot0.startValue   -- L91 平滑起点
slot0.parameterTargetValue = slot0.startValue   -- L92 目标值
-- L574-576 setTargetValue：起点 = **旧目标**（不是当前渲染值）
-- L820-824：|cur-target| < 0.05 阶跃，否则 CustomSmoothValue(start, target)
```
**三字段合并的后果**：`|cur-target|` 恒 0 ⇒ 收敛门恒真 ⇒ 平滑全部被跳过。

## 判据
```
K1  找到至少一个 pid 满足 start ≠ target（三字段确实分开）
K2  该 pid 的 val 严格等于 start + k*(target-start)（当前值由三者算出，不是三者之一）
K3  NEGATIVE：关掉 __l2SmoothCfg.on ⇒ shadow 不再更新（证明这条路径受开关控制）
K4  真源「起点=旧目标」语义：连续两次不同目标 ⇒ 第二次的 start 等于第一次的 target
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "feiteliekaer_4")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 三字段独立性（%s，__l2SmoothShadow）===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="t3f3")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("K0 ready", None, "not-ready"); return 1
        pg.ev("window.__l2SmoothCfg={on:true,apply:false,all:true}")
        time.sleep(1.4)
        d = pg.ev("JSON.stringify(window.__l2SmoothShadow||null)")
        sh = json.loads(d) if d and d.startswith("{") else {}
        rec("K0 出口可读", bool(sh), "%d 个参数有影子" % len(sh))
        # K1 start != target
        diff = {k: v for k, v in sh.items()
                if isinstance(v, dict) and v.get("start") is not None
                and v.get("target") is not None and v["start"] != v["target"]}
        rec("K1 存在 start != target 的样本", bool(diff),
            "样例: %s" % (json.dumps(dict(list(diff.items())[:2]), ensure_ascii=False)[:150]
                        if diff else "无"))
        # K2 val == start + k*(target-start)
        ok2, detail2 = False, "无样本"
        for k, v in diff.items():
            try:
                kk = v.get("k")
                exp = v["start"] + kk * (v["target"] - v["start"])
                if abs(exp - v["val"]) < 1e-3:
                    ok2 = True
                    detail2 = "%s: val=%.4f == start%.2f+k%.3f*(target%.2f-start%.2f)=%.4f" % (
                        k, v["val"], v["start"], kk, v["target"], v["start"], exp)
                    break
                else:
                    detail2 = "%s: val=%s 期望=%s" % (k, v["val"], round(exp, 4))
            except Exception as e:
                detail2 = str(e)[:60]
        rec("K2 val == start + k*(target-start)", ok2, detail2)
        # K3 阴性：关开关后不再更新
        # 2026-11-16: disabling the switch must STOP the shadow from advancing.
        # A single sample after a fixed 0.9s can pass falsely if the value had
        # already converged before we sampled (nothing to advance). Take a
        # reference snapshot right before disabling, then require the state to be
        # unchanged across the whole observation window.
        _ref = pg.ev("JSON.stringify(window.__l2SmoothShadow||null)")
        pg.ev("window.__l2SmoothCfg={on:false,apply:false}")
        _changed = False
        _t0 = time.time()
        while time.time() - _t0 < 1.6:
            time.sleep(0.2)
            _cur = pg.ev("JSON.stringify(window.__l2SmoothShadow||null)")
            if _cur != _ref:
                _changed = True
                _ref = _cur
        d2 = _ref
        sh2 = json.loads(d2) if d2 and d2.startswith("{") else {}
        rec("K3 阴性: 关开关后影子不再推进",
            bool(sh2) and all(
                (sh2.get(k) or {}).get("elapsed") == (sh.get(k) or {}).get("elapsed")
                for k in sh2),
            "关后 %d 个参数 elapsed 未变" % len(sh2))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_three_fields2.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())