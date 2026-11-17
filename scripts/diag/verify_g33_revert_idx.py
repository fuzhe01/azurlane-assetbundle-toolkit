#!/usr/bin/env python3
"""G-33 \u5224\u636e\uff1a`revert_action_index` \u2014\u2014 \u52a8\u4f5c\u7d22\u5f15\u53d8\u5316\u65f6\u53c2\u6570\u56de\u5230 start_value\u3002

## \u771f\u6e90\uff08`live2ddrag.lua`\uff09
```lua
:80    revertActionIndex = revert_action_index == 1
:1373  lastActionIndex = actionListIndex
:1379  if revertActionIndex and lastActionIndex ~= actionListIndex then
           setTargetValue(startValue)
```

## \u5224\u636e
```
R1  \u6570\u636e\u5c42\u6709 revert_action_index=1 \u7684\u884c\uff08\u5168\u5e93 46 \u884c\uff09
R2  \u8be5\u5b57\u6bb5\u80fd\u901a\u8fc7 __l2Rows() \u8bfb\u5230\uff08\u6130\u5219\u6c38\u8fdc\u8bfb\u4e0d\u5230\uff09
R3  \u6b63\u5411\uff1a\u628a\u53c2\u6570\u624b\u52a8\u8bbe\u975e 0 \u2192 \u8c03 reset \u51fa\u53e3 \u2192 \u503c\u88ab\u62c9\u56de start_value
R4  \u9634\u6027\uff1a__l2NoRevertIdx=1 \u5173\u6389 \u2192 \u503c\u505c\u5728\u624b\u52a8\u503c\uff08\u8bc1\u660e\u6539\u52a8\u662f\u5fc5\u9700\u7684\uff09
```

\u6837\u672c\uff1a`kewei_4` / `TouchDrag13`\uff08\u5168\u5e93\u552f\u4e00\u540c\u65f6\u6709 revert_action_index \u4e0e action_list \u7684\u884c\uff09
"""
import io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper

BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "kewei_4")
DRAW = os.environ.get("DRAW", "TouchDrag13")
PARAM = os.environ.get("PARAM", "touch_drag13")
ACTION = os.environ.get("ACTION", "touch_idle4")
ROWS = []

def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))

def main():
    print("=== G-33 revert_action_index \u5224\u636e\uff08%s / %s\uff09===" % (SHIP, DRAW))
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    n_all = 0
    n_model = 0
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            if r.get("revert_action_index") == 1:
                n_all += 1
                if m == SHIP:
                    n_model += 1
    rec("R1 \u6570\u636e\u5c42\u6709 revert_action_index=1 \u7684\u884c", n_all > 0,
        "\u5168\u5e93 %d \u884c\uff0c%s \u5360 %d \u884c" % (n_all, SHIP, n_model))

    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1100, 800), tag="g33")
    try:
        ok = False
        for _ in range(50):
            time.sleep(0.9)
            if pg.ev("(typeof window.__l2CoreRef==='function')?'y':'n'") == "y":
                ok = True
                break
        if not ok:
            rec("R2 \u5b57\u6bb5\u80fd\u901a\u8fc7 __l2Rows() \u8bfb\u5230", None, "not-ready")
            return 1
        time.sleep(2.5)

        got = pg.ev(r"""(()=>{try{const rows=window.__l2Rows()||[];
          const h=rows.filter(r=>String(r.draw||'').toLowerCase()===%s);
          return JSON.stringify(h.map(r=>({d:r.draw, p:r.param, rai:r.revert_action_index, sv:r.start_value})));}catch(e){return 'EXC'}})()"""
                  % json.dumps(DRAW.lower()))
        rec("R2 \u5b57\u6bb5\u80fd\u901a\u8fc7 __l2Rows() \u8bfb\u5230", '"rai":true' in str(got),
            str(got)[:200])

        rd = lambda: pg.ev(r"""(()=>{const c=window.__l2CoreRef();
          const i=c.getParameterIndex(%s);
          return i<0?'-':String(+c.getParameterValueByIndex(i).toFixed(3))})()""" % json.dumps(PARAM))

        # R3 \u6b63\u5411
        pg.ev(r"""(()=>{const c=window.__l2CoreRef();
          c.setParameterValueById(%s, 3); c.update(); return 1})()""" % json.dumps(PARAM))
        time.sleep(0.35)
        v0 = rd()
        pg.ev("window.__l2RevertIdxDbg=null;")
        ret = pg.ev("String(window.__l2ApplyResetIndexAction(%s))" % json.dumps(ACTION))
        time.sleep(0.5)
        v1 = rd()
        dbg = pg.ev("JSON.stringify(window.__l2RevertIdxDbg||null)")
        rec("R3 \u6b63\u5411\uff1a\u7d22\u5f15\u53d8\u5316 \u21d2 \u53c2\u6570\u88ab\u62c9\u56de start_value",
            v0 == "3" and v1 == "0",
            "\u8bbe 3 \u2192 reset(%s) \u8fd4\u56de %s \u2192 \u503c %s\uff1bdbg=%s" % (ACTION, ret, v1, str(dbg)[:90]))

        # R4 \u9634\u6027
        pg.ev("window.__l2NoRevertIdx=1;")
        pg.ev(r"""(()=>{const c=window.__l2CoreRef();
          c.setParameterValueById(%s, 3); c.update(); return 1})()""" % json.dumps(PARAM))
        time.sleep(0.35)
        w0 = rd()
        pg.ev("window.__l2RevertIdxDbg=null;")
        pg.ev("String(window.__l2ApplyResetIndexAction(%s))" % json.dumps(ACTION))
        time.sleep(0.5)
        w1 = rd()
        rec("R4 \u9634\u6027\uff1a\u5173\u6389\u540e\u503c\u505c\u5728\u624b\u52a8\u503c",
            w0 == "3" and w1 == "3",
            "\u8bbe 3 \u2192 %s \u2192 \u503c %s\uff08\u5e94\u505c\u5728 3\uff09" % (w0, w1))
    finally:
        try:
            pg.close()
        except Exception:
            pass
    print()
    print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "g33_revert_idx.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps({"rows": ROWS}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
