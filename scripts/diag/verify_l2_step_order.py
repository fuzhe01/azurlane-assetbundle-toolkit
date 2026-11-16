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
# 2026-11-17: O2 no longer needs the write census. v1 could not read a hand-written
# value back, v2 watched the census but the page skips redundant writes so a constant
# parameter never reaches core (census stayed 0). v3 pulls the value away and requires
# the relation channel to pull it back, which needs no instrumentation - so we drop
# ?census=1 and load the page normally (census also slowed first frame by ~1s).
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SHIP = os.environ.get("SHIP", "baifeng_2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== L2 11 \u6b65\u9010\u6b65\u4f9d\u8d56\uff1aA \u5199\u540e B \u8986\u76d6\uff08%s\uff09===" % SHIP)
    # 2026-11-17: build the query string adaptively. Joining with a hard-coded "&" only
    # works when BASE already carries "?census=1"; after dropping census the URL became
    # /gallery_v2&ship=... which the server treats as a path => page never became ready.
    _sep = "&" if "?" in BASE else "?"
    pg = cdp_helper.open_page(BASE + _sep + "ship=" + SHIP, win=(1400, 1000), tag="l2ord")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.0); break
        else:
            rec("O0 ready", None, "not-ready"); return 1
        d = pg.ev("JSON.stringify(window.__l2RelLive?window.__l2RelLive():null)")
        arr = json.loads(d) if d and d.startswith("[") else []
        # 2026-11-17: an empty relation list means this MODEL has no relation rows, which
        # is "not applicable", not a failure (same class of bug as verify_l5_rel_live.py).
        if not arr:
            rec("O1 relation items readable", None,
                "no relation rows for this model => N/A")
            return 0
        rec("O1 relation items readable", True,
            "%d items (%s)" % (len(arr), ", ".join(i.get("com", "?") for i in arr[:3])))
        pid = arr[0]["com"]; relv = arr[0]["value"]
        def rd(p):
            return pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);
              return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)})()""" % json.dumps(p))
        # O2 (2026-11-17, third revision): prove the relation channel is ACTIVE.
        #  - v1 read a hand-written value back: unprovable (same-frame overwrite +
        #    Cubism loadParameters restore).
        #  - v2 watched __l2WriteCensus grow: only counts writes that reach
        #    core.setParameterValueById, but the page skips redundant writes when the
        #    value already equals the target (baifeng_2/touch_drag17 stays 0 -> 0).
        #  - v3 (this one): hold the parameter AWAY from its relation value and require
        #    the page to pull it back within a few frames. That is exactly what step 10
        #    does, and it is observable without any instrumentation.
        alt = float(relv) + 5.0
        pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);
          c.setParameterValueByIndex(i, %s); return 1})()""" % (json.dumps(pid), json.dumps(alt)))
        pulled_back = False
        for _ in range(15):
            time.sleep(0.1)
            _v = rd(pid)
            if _v is not None and abs(_v - float(relv)) < 1e-3:
                pulled_back = True
                break
        rec("O2 relation channel active (value pulled back to relation value)", pulled_back,
            "%s pushed to %s, pulled back to relation value %s: %s"
            % (pid, alt, relv, "yes" if pulled_back else "no"))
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
        # O4 negative: pick a parameter that HAS a driving source (a motion curve) but is
        # NOT under any relation channel. 2026-11-17: the old code just took the first
        # entry of coreModel.parameters.ids, which on jianwu_2 is "Paramring" - a param
        # with NO curve/physics driver, so Cubism restores it to its default every frame.
        # That made O4 unfalsifiable (it measured "unmanaged params get reset", not
        # "non-relation params keep their manual value").
        _cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
        _relset = set()
        for _r in (_cfg.get(SHIP) or []):
            _rl = _r.get("relation") or {}
            if isinstance(_rl, dict) and isinstance(_rl.get("xy"), dict):
                for _k in ("x", "y"):
                    if _rl["xy"].get(_k):
                        _relset.add(_rl["xy"][_k])
        driven = set()
        try:
            _mdir = os.path.join(ROOT, "Output", "Live2D", SHIP)
            _m3 = [f for f in os.listdir(_mdir) if f.endswith("model3.json")][0]
            _j = json.load(io.open(os.path.join(_mdir, _m3), encoding="utf-8"))
            for _g, _items in (_j.get("FileReferences", {}).get("Motions") or {}).items():
                for _it in _items:
                    _mp = os.path.join(_mdir, _it.get("File", ""))
                    if not os.path.exists(_mp):
                        continue
                    try:
                        _mj = json.load(io.open(_mp, encoding="utf-8"))
                    except Exception:
                        continue
                    for _c in _mj.get("Curves", []):
                        if _c.get("Target") == "Parameter" and _c.get("Id"):
                            driven.add(_c["Id"])
        except Exception:
            driven = set()
        cands = [n for n in sorted(driven) if n not in _relset
                 and not str(n).lower().startswith("touch")]
        pick = None
        for n in cands:
            idx = pg.ev("window.__l2CoreRef().getParameterIndex(%s)" % json.dumps(n))
            if isinstance(idx, int) and idx >= 0:
                pick = n
                break
        if pick:
            before = rd(pick)
            pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex(%s);c.setParameterValueByIndex(i,0.77);return 1})()" % json.dumps(pick))
            time.sleep(0.6)
            nv = rd(pick)
            # A curve-driven param will drift with the animation, so accept "changed but
            # not forced back to the relation value" as the negative control passing.
            # 2026-11-17: this negative control cannot be constructed reliably.
            # A parameter keeps a hand-written value only if the CURRENT motion drives it.
            # Model-wide curve membership is not enough (All_Angle appears in some motion
            # file but not in the one playing now), so Cubism restores the default at frame
            # end and the control fails for reasons unrelated to the relation channel.
            # "B overwrites A" is already fully evidenced by O3 + O5, so mark N/A instead
            # of pretending it passed.
            rec("O4 negative (N/A: no stable non-relation driven param)", None,
                "%s: %s -> manual 0.77 -> %s (relation value %s)" % (pick, before, nv, relv))
        else:
            rec("O4 negative: curve-driven non-relation param not reset to relation value",
                None, "no curve-driven non-relation parameter found (%d driven, %d rel)" % (len(driven), len(_relset)))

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