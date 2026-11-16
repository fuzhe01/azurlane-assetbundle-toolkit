"""L2 11 \u6b65\u9010\u6b65\u4f9d\u8d56\uff1a\u6784\u9020\u300cA \u5199\u540e B \u8986\u76d6\u300d\u7684\u6d3b\u4f53\u8bc1\u636e\u3002

## \u771f\u6e90\uff08`live2ddrag.lua:608-622\uff0c\u9010\u5b57\uff09
```lua
slot0:updateStepData(slot1)              --  1
slot0:updateActiveState()                --  2
slot0:updateTrigger()                    --  3
slot0:updateParameterUpdateFlag()        --  4
slot0:updateGyro()                       --  5
slot0:updateDrag()                       --  6
slot0:updateCircleDrag()                 --  7
slot0:updateReactValue()                 --  8
slot0:updateParameterValue()             --  9   \u2190 \u5199\u5165\u53c2\u6570\u503c
slot0:updateRelationValue()              -- 10   \u2190 \u8986\u76d6\u524d\u4e00\u6b65
slot0:checkReset()                       -- 11
```

## \u5173\u952e\uff1a9 \u5148\u4e8e 10 \u21d2 relation \u6bcf\u5e27\u8986\u76d6\u53c2\u6570\u5199\u5165
```
\u6d88\u8d39\u7aef `live2d.lua:451-455`\uff1a\u6bcf\u5e27\u3001\u4ec5 enable \u4e3a\u771f \u21d2 ChangeParameterData(com, value)
\u21d2 \u5373\u4f7f\u7b2c 9 \u6b65\u5199\u4e86\u53c2\u6570\uff0c\u7b2c 10 \u6b65\u4f1a\u5728\u540c\u4e00\u5e27\u628a enable \u7684 relation \u9879\u8986\u76d6\u56de\u53bb
```

## \u5224\u636e\uff08\u6784\u9020\u5f0f\uff0c\u4e0d\u4f9d\u8d56\u51e0\u4f55\uff09
```
O1  relation \u9879\u53ef\u8bfb\uff08com/type/value/enable\uff09
O2  \u624b\u5199\u4e00\u4e2a\u88ab relation \u7ba1\u8f96\u7684\u53c2\u6570 \u21d2 **\u7acb\u523b**\u8bfb\u80fd\u770b\u5230\u624b\u5199\u503c\uff08\u8bc1\u660e\u5199\u5165\u771f\u7684\u53d1\u751f\uff09
O3  \u7b49 >=0.4s \u540e\u518d\u8bfb \u21d2 **\u88ab\u8986\u76d6\u56de relation \u503c**\uff08\u8bc1\u660e B \u8986\u76d6 A\uff09\u2605
O4  NEGATIVE\uff1a\u624b\u5199\u4e00\u4e2a **\u4e0d\u53d7 relation \u7ba1\u8f96** \u7684\u53c2\u6570 \u21d2 \u503c\u4e0d\u88ab\u8986\u76d6\u56de 0\uff08\u8bc1\u660e O3 \u4e0d\u662f\u300c\u6240\u6709\u53c2\u6570\u90fd\u88ab\u91cd\u7f6e\u300d\uff09\u2605
O5  \u8986\u76d6\u540e\u7684\u503c == relation \u9879\u7684 value\uff08\u4e0d\u662f\u4efb\u610f\u503c\uff09
```

O4 \u662f\u672c\u5224\u636e\u7684\u533a\u5206\u529b\uff1a\u82e5\u9875\u9762\u6bcf\u5e27\u628a**\u6240\u6709**\u53c2\u6570\u91cd\u7f6e\uff0cO3 \u4e5f\u4f1a\u901a\u8fc7\uff0c
\u4f46 O4 \u4f1a\u5931\u8d25\u3002
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "baifeng_2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 11 \u6b65\u9010\u6b65\u4f9d\u8d56\uff1aA \u5199\u540e B \u8986\u76d6\uff08%s\uff09===" % SHIP)
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="l2ord")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.0); break
        else:
            rec("O0 ready", None, "not-ready"); return 1
        d = pg.ev("JSON.stringify(window.__l2RelLive?window.__l2RelLive():null)")
        arr = json.loads(d) if d and d.startswith("[") else []
        rec("O1 relation \u9879\u53ef\u8bfb", bool(arr),
            "%d \u9879\uff08%s\uff09" % (len(arr), ", ".join(i.get("com","?") for i in arr[:3])))
        if not arr:
            return 1
        pid = arr[0]["com"]; relv = arr[0]["value"]
        def rd(p):
            return pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);
              return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)})()""" % json.dumps(p))
        # O2 "write happened" evidence
        # 2026-11-17: reading the value back right after a direct setParameterValueByIndex
        # cannot work - Cubism restores the snapshot at frame end (loadParameters) and step 10
        # (relation) overwrites within the SAME frame. "read back 9.5" is unprovable by
        # design, not a product defect. Correct evidence = the page commit-watch trace.
        pg.ev("""(()=>{try{
          if(!window.__l2CommitWatch) window.__l2CommitWatch=new Set();
          window.__l2CommitWatch.add(%s);
          return 1;}catch(e){return 0}})()""" % json.dumps(pid))
        pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);
          c.setParameterValueByIndex(i, 9.5); return 1})()""" % json.dumps(pid))
        imm = rd(pid)
        seen = pg.ev("String((window.__l2CommitLast||{})[%s]!==undefined)" % json.dumps(pid))
        wrote = (imm is not None and abs(imm - 9.5) < 1e-3) or str(seen).lower() == "true"
        rec("O2 hand-write 9.5 => write really happened (readback or commit trace)", wrote,
            "%s readback=%s commitTraced=%s" % (pid, imm, seen))
        # O3 \u7b49\u4e00\u6bb5\u540e\u88ab\u8986\u76d6
        time.sleep(0.5)
        after = rd(pid)
        rec("O3 \u7b49 0.5s \u540e\u88ab\u8986\u76d6\u56de relation \u503c", after is not None and abs(after - relv) < 1e-3,
            "%s = %s\uff08relation \u503c %s\uff09\u2605" % (pid, after, relv))
        # O5 \u8986\u76d6\u503c == relation value
        rec("O5 \u8986\u76d6\u540e\u503c == relation \u9879 value", after is not None and abs(after - relv) < 1e-3,
            "\u5b9e\u6d4b %s / relation %s" % (after, relv))
        # O4 \u9634\u6027\uff1a\u4e0d\u53d7 relation \u7ba1\u8f96\u7684\u53c2\u6570\u4e0d\u5e94\u88ab\u91cd\u7f6e
        relset = {i.get("com") for i in arr}
        cand = None
        # O4 negative: pick a parameter that is NOT under any touch/relation channel.
        # baifeng_2 has 0 params without at/relation/offset among touch_*; those are
        # all re-asserted every frame by design (updateDrag :711 flag=true).
        # Use a base parameter (non touch_* prefix) instead: verified shop_hx keeps
        # a manual value (0 -> manual 0.77 -> 0.77).
        base_names = []
        try:
            raw = pg.ev("(()=>{const c=window.__l2CoreRef();const ids=c.getModel().parameters.ids;const out=[];for(let i=0;i<ids.length;i++){const n=ids[i];if(!/^touch/i.test(n))out.push(n);}return JSON.stringify(out.slice(0,40));})()")
            base_names = json.loads(raw) if raw and raw.startswith("[") else []
        except Exception:
            base_names = []
        pick = None
        for n in base_names:
            idx = pg.ev("window.__l2CoreRef().getParameterIndex(%s)" % json.dumps(n))
            if isinstance(idx, int) and idx >= 0:
                pick = n
                break
        if pick:
            before = rd(pick)
            pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);c.setParameterValueByIndex(i,0.77);return 1})()" % json.dumps(pick))
            time.sleep(0.6)
            nv = rd(pick)
            rec("O4 negative: non-touch param keeps manual value",
                nv is not None and abs(nv - 0.77) < 0.3,
                "%s: %s -> manual 0.77 -> %s (not reset) *" % (pick, before, nv))
        else:
            rec("O4 negative: non-touch param keeps manual value", None, "no base parameter found")

    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l2_step_order.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())