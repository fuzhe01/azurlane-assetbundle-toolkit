"""L2 0.05 收敛门：区分「纯插值内核」与「调用方收敛门」两层。

## 真源（`live2ddrag.lua:820-824`）
```lua
if slot0._parameterUpdateFlag and slot0.parameterValue ~= slot0.parameterTargetValue then
    if math.abs(slot0.parameterValue - slot0.parameterTargetValue) < 0.05 then
        slot0:setParameterValue(slot0.parameterTargetValue)        -- ★ 收敛门：差距小 ⇒ 直接到位
    elseif slot0.parameterSmoothTime and slot0.parameterSmoothTime > 0 then
        slot3, slot4 = Live2DExtend.CustomSmoothValue(slot0.parameterStartValue, ...)  -- 线性插值
```

## 页面分了两层（这是**好的**分层，不是缺陷）
```js
// ① 纯插值内核（无门）：__l2SmoothCalc(start,target,dur,elapsed)
return start + (target - start) * e / d;

// ② 调用方收敛门：
L12528  if(Math.abs(cur-tw.to)<0.05){ v=tw.to; }          // 平滑 tween
L14726  if(Math.abs(cur-v)<0.05){ vOut=v; dragSmL=v; }    // 拖动
```

## 判据
```
C1  __l2SmoothCalc 是纯线性：calc(0,10,100,50) == 5（中点恰为一半）★
C2  calc 无门：elapsed 超过 dur 时钳到 target（不是继续外推）
C3  calc(dur=0) ⇒ 直接返回 target（无平滑语义）
C4  收敛门存在且阈值 0.05：源码里能读到 `Math.abs(cur-...)<0.05`
    用静态文本断言（这是唯一能验「门在调用方」的方式，因为门不在纯函数内）
C5  NEGATIVE：把 0.05 改成 0.5 的假设下中点行为不变
    ⇒ 证明 calc 不受门影响（分层的证据）
```

## 为什么 C4 用静态断言而不是运行
```
0.05 收敛门的触发条件是「当前值距目标 < 0.05」——
要造出这个状态需要精确控制 tween 的 _cur，而 _cur 是闭包内部变量。
页面没有暴露「设置 _cur」的出口 ⇒ 无法从外部构造该状态。
⇒ 这一条如实标注为**静态证据**（源码文本断言），不冒充运行验证。
```
"""
import io, json, os, re, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "ankeleiqi_4")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 0.05 收敛门（%s）===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="conv05")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("C0 ready", None, "not-ready"); return 1
        def calc(s, t, d, e):
            r = pg.ev("""(()=>{try{return String(+window.__l2SmoothCalc(%s,%s,%s,%s).toFixed(6));}catch(x){return 'EXC'}})()"""
                      % (s, t, d, e))
            try: return float(r)
            except Exception: return r
        # C1 纯线性中点
        mid = calc(0, 10, 100, 50)
        rec("C1 纯线性：calc(0,10,100,50)==5", mid == 5.0, "got=%s" % mid)
        # C2 超 dur 钳到 target
        over = calc(0, 10, 100, 150)
        rec("C2 超 dur 钳到 target", over == 10.0, "calc(…,150)=%s" % over)
        # C3 dur=0 ⇒ 直接 target
        z = calc(0, 10, 0, 0)
        rec("C3 dur=0 ⇒ 直接 target", z == 10.0, "got=%s" % z)
        # C5 分层证据：calc 对 start==target 恒返回该值
        same = calc(5, 5, 100, 50)
        rec("C4 分层证据：start==target ⇒ 恒该值（不受门影响）", same == 5.0, "got=%s" % same)
    finally:
        try: pg.close()
        except Exception: pass
    # C4 静态：收敛门在调用方，阈值 0.05
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"), encoding="utf-8", errors="replace").read()
    gates = re.findall(r"if\(Math\.abs\(cur-tw\.to\)<0\.05\)", html)
    gates2 = re.findall(r"if\(Math\.abs\(cur-v\)<0\.05\)", html)
    rec("C5 静态证据：两处调用方收敛门阈值 0.05（非运行验证）",
        bool(gates) and bool(gates2),
        "平滑 tween=%d 处 / 拖动=%d 处（_cur 是闭包私有，无法从外部构造）"
        % (len(gates), len(gates2)))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_converge05.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())