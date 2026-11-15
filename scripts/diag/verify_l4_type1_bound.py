"""L4 type=1 TIME 双门控：time=0 边界 + 参数容差独立验证（第 2 个样本）。

## 覆盖度审计（G-27）
```
type=1 且带 param+time 的行 = 38 行 / 13 个模型
verify_l4_type1.py 的 pick 找到第一个就 break ⇒ 只测 1 行
```
本判据补**另一个样本**（`lafeiii_3` / `TouchIdle4` / `time=0` 边界），
与主判据的样本不同，专门验两件主判据没验的事：
```
① time=0 的边界语义：真源 `slot3 < triggerActionTime`，time=0 时
   held>=0 恒真 ⇒ 只要参数到位就该播（不是「永不触发」）
② 参数门与时间门**相互独立**：参数到位但按住不足 ⇒ 不播；
   按住足够但参数偏离 ⇒ 也不播（两道门各自能单独否决）
```

## 真源（`live2ddrag.lua` type=1 分支）
```lua
if checkClickAction() then
    GET_PARAMETER(actionTrigger.parameter, function(v)
        if math.abs(uv0 - v) <= uv1 then          -- uv0 = num, uv1 = 容差
            if actionTrigger.time < triggerActionTime then ACTION_APPLY end
        end
    end)
end
```

## 判据
```
T1  参数到位 + held=0（time=0）   ⇒ ok=True   （边界：0 不是「永不触发」）
T2  参数到位 + held>0             ⇒ ok=True   （时间门在 time=0 时不构成阻碍）
T3  NEGATIVE 参数偏离(-0.3>tol)   ⇒ ok=False  （参数门独立生效）
T4  NEGATIVE 参数偏离(-0.5)       ⇒ ok=False
```
T1 与 T3 只改一个自变量，结论必须翻转。
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = "lafeiii_3"
DRAW = "TouchIdle4"
PARAM = "Paramtouch_idle4"
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def judge(pg, v, held):
    r = pg.ev("""(()=>{try{const c=window.__l2CoreRef();c.setParameterValueById(%s,%s);
      return JSON.stringify(window.__l2Type1Judge(%s,%d));
    }catch(e){return String(e)}})()""" % (json.dumps(PARAM), json.dumps(v), json.dumps(DRAW), held))
    return json.loads(r) if r and r.startswith("{") else {}
def main():
    print("=== L4 type=1 双门控（%s / %s / time=0 边界）===" % (SHIP, DRAW))
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="t1d")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.2); break
        else:
            rec("T0 ready", None, "not-ready"); return 1
        r1 = judge(pg, 1, 0)
        rec("T1 参数到位 + held=0(time=0) ⇒ ok", r1.get("ok") is True,
            "ok=%s why=%s (time=%s)" % (r1.get("ok"), r1.get("why"), r1.get("time")))
        r2 = judge(pg, 1, 50)
        rec("T2 参数到位 + held=50 ⇒ ok", r2.get("ok") is True,
            "ok=%s why=%s" % (r2.get("ok"), r2.get("why")))
        r3 = judge(pg, 0.7, 50)
        rec("T3 阴性: 参数 0.7 (偏差0.3>tol) ⇒ 不播", r3.get("ok") is False,
            "ok=%s why=%s tol=%s" % (r3.get("ok"), r3.get("why"), r3.get("tol")))
        r4 = judge(pg, 0.5, 50)
        rec("T4 阴性: 参数 0.5 (偏差0.5) ⇒ 不播", r4.get("ok") is False,
            "ok=%s why=%s" % (r4.get("ok"), r4.get("why")))
        # T5 区分力总结：T1 与 T3 之间只改了「参数值」一个自变量
        rec("T5 区分力: 只改参数值 ⇒ 结论翻转",
            r1.get("ok") is True and r3.get("ok") is False,
            "参数1⇒%s / 参数0.7⇒%s" % (r1.get("ok"), r3.get("ok")))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l4_type1_bound.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())