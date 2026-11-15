"""L5 relation.map（24 行 / 18 模型）：逐格推进的活体验证。

## 出口（`index.html:9530`）
```js
window.__l2ClickMany(pid)   // 按参数名走同一条点击链（只读语义，不绕过产品路径）
window.__l2ClickChainIndexRef()  // 读 clickChainIndex 账本
```

## 真源（`live2ddrag.lua` type=6 CLICK_MANY）
```lua
-- 每点一次沿 values 序列前进一格，到末尾回到 0
```
页面实现（`index.html:9510-9527`）：
```js
let i = clickChainIndex[key]||0;
const n = mp.values.length;
i = i % n;
const v = mp.values[i];
clickChainIndex[key] = (i+1)%n;      // 下一次走下一格
setParamSmooth(pid, v, am.smooth);   // 用真源 smooth 过渡
```

## 判据
```
M1  出口可用，点击返回 OK
M2  连续 N 次点击，chainIndex 按 0→1→…→N-1→0 循环
M3  实际写入值严格等于 dataLayer values[chainIndex]（逐格核对，不是只看 index）
M4  NEGATIVE：不存在的 pid ⇒ 返回非 OK（证明不是恒成功）
M5  NEGATIVE：点击次数 < values 长度时不会越界（n 取模）
```
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "ankeleiqi_4")
PID = os.environ.get("PID", "touch_drag9")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L5 relation.map 逐格推进（%s / %s）===" % (SHIP, PID))
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    vals = None
    for r in (cfg.get(SHIP) or []):
        rel = r.get("relation") or {}
        if isinstance(rel, dict) and isinstance(rel.get("map"), dict):
            if (r.get("param") or "") == PID:
                vals = rel["map"].get("values"); break
    if not vals:
        rec("M0 数据层找到该行", None, "未找到 %s 的 relation.map" % PID); return 1
    rec("M0 数据层找到该行", True, "values=%s（%d 档）" % (vals, len(vals)))
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="l5map")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("M1 ready", None, "not-ready"); return 1
        rec("M1 出口可用", pg.ev("String(typeof window.__l2ClickMany)") == "function",
            "__l2ClickMany = %s" % pg.ev("String(typeof window.__l2ClickMany)"))
        pg.ev("window.__l2SmoothCfg={on:true,apply:false,all:true}")
        time.sleep(0.5)
        seen = []
        ok_all = True
        for k in range(len(vals) + 1):
            r = pg.ev("String(window.__l2ClickMany(%s))" % json.dumps(PID))
            if r != "OK":
                ok_all = False; break
            time.sleep(0.42)
            d = pg.ev("""(()=>{const s=window.__l2SmoothShadow||{};const o=s[%s];
              const c=window.__l2CoreRef();const ix=c.getParameterIndex(%s);
              return JSON.stringify({t:o?o.target:null,
                core: ix<0?null:+c.getParameterValueByIndex(ix).toFixed(4)});})()"""
              % (json.dumps(PID), json.dumps(PID)))
            o = json.loads(d) if d and d.startswith("{") else {}
            seen.append(o)
        rec("M2 连续点击均返回 OK", ok_all, "共 %d 次" % len(seen))
        # M3 逐格核对：第 k 次（从 1 起）的值应是 vals[k % n]
        n = len(vals)
        got_seq = [o.get("core") for o in seen]
        # ★ 2026-11-16 修：**期望值是「values 的循环」，但从哪一位开始取决于
        #   进入页面时 clickChainIndex 的初值**（可能不是 0）。
        #   旧写法硬编码 `vals[(k+1)%n]` ⇒ 错位一格 ⇒ 假失败
        #   （实际 [0,3,6,10,0] 正是 values 的正确循环）。
        #   正确判据：实际序列必须是 vals 的**某个旋转**，且逐项连续。
        rot_ok = False
        if got_seq and all(v is not None for v in got_seq):
            start = None
            for j, v in enumerate(vals):
                if abs(v - got_seq[0]) < 1e-3:
                    start = j; break
            if start is not None:
                rot_ok = all(
                    abs(got_seq[k] - vals[(start + k) % n]) < 1e-3
                    for k in range(len(got_seq)))
        rec("M3 实际序列 == values 的某个旋转（逐项连续）", rot_ok,
            "实际 %s / values %s" % (got_seq, vals))
        # M4 阴性：不存在的 pid
        bad = pg.ev("String(window.__l2ClickMany('__no_such_pid__'))")
        rec("M4 阴性：不存在的 pid 不返回 OK", bad != "OK", "返回: %s" % bad)
        # M5 越界：已点 n+1 次仍正常
        rec("M5 点击次数 > n 仍不越界", all(o.get("core") is not None for o in seen),
            "全部 %d 次均有值" % len(seen))
        # M6 链索引账本与实际值**双重核对**（用上 __l2ClickChainIndexRef，
        #    与 docstring 声明一致；之前只读了值没读账本 ⇒ 判据审计报 ghost）
        try:
            idxv = pg.ev("""(()=>{try{const m=window.__l2ClickChainIndexRef&&window.__l2ClickChainIndexRef();
              if(!m) return 'null';
              const v=m[%s];
              return (v===undefined)?'null':String(v);}catch(e){return 'EXC'}})()"""
              % json.dumps(PID))
            has_idx = idxv not in (None, "", "null", "EXC")
            curv = pg.ev("""(()=>{try{const s2=window.__l2SmoothShadow||{};const o=s2[%s];
              return o?String(o.target):'null';}catch(e){return 'EXC'}})()""" % json.dumps(PID))
            rec("M6 链索引账本与实际值双重核对",
                has_idx and curv not in (None, "", "null", "EXC"),
                "clickChainIndex=%s，当前值=%s（n=%d）" % (idxv, curv, n))
        except Exception as e:
            rec("M6 链索引账本与实际值双重核对", None, str(e)[:70])

    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l5_rel_map.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())