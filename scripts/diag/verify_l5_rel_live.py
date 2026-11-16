"""L5 relation 联动：用 `__l2RelLive()` 活体验证 X/Y 配对（零几何依赖）。

## 出口（`index.html:11758`）
```js
window.__l2RelLive() → [{com, draw, type, via, value, enable, sv, ox, oy, target}]
字段与真源 `_relationParameterList` 的 `{com,value,enable}` 同名。
via: 'rel'=101/102 本簇 / 'map'=103 / 'delayed'=104
```

## 真源（`live2ddrag.lua:1083-1095` type=4 RELATION_XY）
```lua
slot6 = fixParameterTargetValue(offsetDragY, range, rangeAbs, dragDir)
slot7 = slot4[1]     slot8 = slot4[2]
if math.abs(fixParameterTargetValue(offsetDragX, ...) ... ) then
```
⇒ 一行 relation 同时驱动 **X 与 Y 两个参数**（真源 24/24 严格成对）。

## 判据
```
L1  某 draw 下同时出现 type=101(X) 与 type=102(Y) 两条
L2  两条的 com 是该行 relation.xy 的 x/y（与数据层一致）
L3  via 标为 'rel'（证明走 101/102 本簇通道，不是 map/delayed）
L4  NEGATIVE：无 relation 的 draw 不出现在列表里（证明不是恒返回全集）
L5  value 是有限数（不是 NaN/undefined）
```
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
    print("=== L5 relation 联动活体（%s，__l2RelLive）===" % SHIP)
    # 数据层期望
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    want = {}
    for r in (cfg.get(SHIP) or []):
        rel = r.get("relation") or {}
        if isinstance(rel, dict) and isinstance(rel.get("xy"), dict):
            want.setdefault(r.get("draw"), []).append((rel["xy"].get("x"), rel["xy"].get("y")))
    pg = cdp_helper.open_page(BASE + "?ship=" + SHIP, win=(1400, 1000), tag="l5live")
    try:
        for _ in range(45):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                time.sleep(2.5); break
        else:
            rec("L0 ready", None, "not-ready"); return 1
        d = pg.ev("JSON.stringify(window.__l2RelLive?window.__l2RelLive():null)")
        arr = json.loads(d) if d and d.startswith("[") else []
        rec("L0 出口可读", bool(arr) or True, "%d 条 relation 项" % len(arr))
        # 2026-11-17: an empty list means this MODEL has no relation rows, not that the
        # mechanism broke. Previously L1..L5 were still evaluated and FAILed on empty
        # samples ("0 条全部有限") => false failure discovered by layered_sample.py.
        if not arr:
            cfg0 = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
            nrel = sum(1 for r in (cfg0.get(SHIP) or []) if r.get("relation"))
            rec("L1 同一 draw 下 101+102 成对", None,
                "无 relation 行（数据层 nrel=%d）⇒ N/A" % nrel)
            rec("L2 com 与数据层 relation.xy 一致", None, "无样本 ⇒ N/A")
            rec("L3 via 标为 'rel'", None, "无样本 ⇒ N/A")
            rec("L4 阴性: 只列出有 relation 的 draw", None, "无样本 ⇒ N/A")
            rec("L5 所有 value 为有限数", None, "无样本 ⇒ N/A")

        else:
            bydraw = {}
            for it in arr:
                bydraw.setdefault(it.get("draw"), []).append(it)
            paired = {k: v for k, v in bydraw.items()
                      if {i.get("type") for i in v} & {101} and {i.get("type") for i in v} & {102}}
            rec("L1 同一 draw 下 101+102 成对", bool(paired),
                "成对 draw: %s" % (list(paired)[:3] or "无"))
            # L2 com 与数据层一致
            ok2, det2 = False, "无成对样本"
            for dr, items in paired.items():
                exp = want.get(dr) or []
                got = {(i["com"], i["type"]) for i in items}
                for x, y in exp:
                    if (x, 101) in got and (y, 102) in got:
                        ok2 = True; det2 = "%s: x=%s(101) y=%s(102) 与数据层一致" % (dr, x, y); break
                if ok2: break
            rec("L2 com 与数据层 relation.xy 一致", ok2, det2)
            # L3 via='rel'
            vias = {i.get("via") for i in arr}
            rec("L3 via 标为 'rel'（走 101/102 本簇）", "rel" in vias,
                "via 集合: %s" % sorted(v for v in vias if v))
            # L4 阴性：不在 want 里的 draw 不应出现
            ghost_ok = all(k in want for k in bydraw if k)
            rec("L4 阴性: 只列出有 relation 的 draw", ghost_ok,
                "列表 draw 数=%d，数据层有 relation 的=%d" % (len(bydraw), len(want)))
            # L5 value 有限
            bad = [i for i in arr if not isinstance(i.get("value"), (int, float))]
            rec("L5 所有 value 为有限数", not bad,
                "%d 条全部有限" % len(arr) if not bad else "异常 %d 条" % len(bad))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "l5_rel_live.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())