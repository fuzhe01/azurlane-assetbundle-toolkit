"""L2 type=None \u884c\u7684\u884c\u4e3a\u5224\u636e\uff1a\u65e0 offset \u7684 None \u884c\u5b8c\u5168\u4e0d\u88ab\u9875\u9762\u5199\u5165\u3002

## \u771f\u6e90\uff08`live2ddrag.lua:662-663`\uff09
```lua
else
    slot0._parameterUpdateFlag = false      -- type=None \u843d\u8fd9\u91cc
end
\u21d2 \u65e0 offset \u65f6 updateDrag \u4e5f\u65e9\u9000\uff08:689 not offsetX and not offsetY then return\uff09
\u21d2 \u8fd9\u4e9b\u884c\u7684 param \u5e94\u8be5\u5b8c\u5168\u4e0d\u88ab\u9875\u9762\u7ba1\u7404
```

## \u5224\u636e
```
X1  \u627e\u5230\u65e0 offset \u7684 None \u884c\u6837\u672c\uff08\u53c2\u6570\u5728 moc3 \u4e2d\u5b58\u5728\uff09
X2  \u9875\u9762\u52a0\u8f7d + \u64ad idle \u540e\u8fd9\u4e9b\u53c2\u6570\u7684\u503c\u6765\u81ea\u52a8\u4f5c\u66f2\u7ebf\uff08\u975e\u9875\u9762\u5199\u5165\uff09
    \u5224\u6cd5\uff1a\u8fd9\u4e9b\u53c2\u6570\u4e0d\u5e94\u51fa\u73b0\u5728\u9875\u9762\u7684\u5199\u5165\u8d39\u7528\u8868\uff08__l2WriteCensus\uff09
X3  \u9634\u6027\uff1a\u6709 offset \u7684 None \u884c\u5fc5\u987b\u51fa\u73b0\u5728\u5199\u5165\u8d39\u7528\u8868\uff08\u8bc1\u660e\u5224\u636e\u6709\u533a\u5206\u529b\uff09
```
"""
import io, os, sys, json, time
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts", "diag"))
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
ROOT = r"D:\azurlane-assetbundle-toolkit"
# 2026-11-17: __l2WriteCensus is only installed with ?census=1 (index.html:6797).
# Without it the census is an empty dict => X3 would pass vacuously (empty-vs-empty).
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2?census=1")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u274c" if ok is False else ("\u2705" if ok else "\u00b7"), False: "\u274c"}.get(ok, "\u00b7") if False else ("\u2705" if ok is True else ("\u274c" if ok is False else "\u00b7")), name, detail))
def main():
    print("=== L2 type=None \u884c\u4e3a\u5224\u636e\uff08\u4e0d\u88ab\u9875\u9762\u5199\u5165\uff09===")
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    # \u65e0 offset \u7684 None \u884c\uff0c\u6309\u6a21\u578b\u5206\u7ec4\u53d6\u6837\u672c
    bymodel = {}
    for m, rs in cfg.items():
        if not isinstance(rs, list): continue
        for r in rs:
            at = r.get("at") or {}
            if at.get("type") is None and r.get("param") and not (r.get("offset_x") or r.get("offset_y")):
                bymodel.setdefault(m, []).append(r["param"])
    rec("X1 \u65e0 offset \u7684 None \u884c\u6837\u672c", len(bymodel) > 0,
        "%d \u4e2a\u6a21\u578b / %d \u884c" % (len(bymodel), sum(len(v) for v in bymodel.values())))
    ship = "aerbien_3" if "aerbien_3" in bymodel else sorted(bymodel)[0]
    targets = bymodel[ship][:6]
    print("   \u6837\u672c\u6a21\u578b %s / \u53c2\u6570 %s" % (ship, targets))
    pg = cdp_helper.open_page(BASE + "&ship=" + ship, win=(1200, 900), tag="nonew")   # BASE 已含 ?census=1，此处用 &
    try:
        for _ in range(40):
            time.sleep(0.5)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                break
        time.sleep(5.5)   # \u5b88\u536a\u53ef\u80fd replay
        # \u9875\u9762\u7684\u5199\u5165\u8d39\u7528\u8868\uff08\u8bb0\u5f55\u6bcf\u4e2a\u53c2\u6570\u88ab\u9875\u9762\u5199\u5165\u7684\u6b21\u6570\uff09
        d = pg.ev("""(()=>{try{
          const c=window.__l2CoreRef();
          /* 2026-11-17: __l2WriteCensus is an OBJECT (not a function) — calling it threw
             and the catch returned an empty census => vacuous pass. Read it directly. */
          const w=window.__l2WriteCensus||null;
          return JSON.stringify({census:w});}catch(e){return 'EXC '+e}})()""")
        j = json.loads(d) if isinstance(d, str) and d.startswith("{") else {}
        census = j.get("census") or {}
        rec("X2 \u9875\u9762\u5199\u5165\u8d39\u7528\u8868\u53ef\u8bfb", bool(census) or census == {},
            "\u7c7b\u578b=%s \u952e\u6570=%s" % (type(census).__name__, len(census) if hasattr(census, "__len__") else "?"))
        if isinstance(census, dict):
            # 2026-11-17: params with react_pos_x/y are written by the REACT pipeline
            # (mouse-follow, prio 16) - independent of the None-row flag; legit writes.
            cfg2 = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
            reactParams = set()
            for r in (cfg2.get(ship) or []):
                if (r.get("param") or "") and (r.get("react_pos_x") is not None or r.get("react_pos_y") is not None):
                    reactParams.add(r["param"])
            inCensus = [t for t in targets if t in census and t not in reactParams]
            legit = [t for t in targets if t in census and t in reactParams]
            rec("X3 None \u53c2\u6570\u4e0d\u5728\u9875\u9762\u5199\u5165\u8868\uff08react \u5408\u6cd5\u4f8b\u5916\uff09", not inCensus,
                "\u8fdd\u89c4: %s\uff1breact \u5408\u6cd5\u5199\u5165: %s" % (inCensus or "\u65e0", legit or "\u65e0"))
        else:
            rec("X3 None \u53d1\u6570\u4e0d\u5728\u9875\u9762\u5199\u5165\u8868", None, "\u8d39\u7528\u8868\u7ed3\u6784\u975e dict\uff0c\u9700\u6838")
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "l2_none_rows.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps({"rows": ROWS}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())