"""\u5c3a\u5ea6\u5b57\u6bb5\u53e3\u5f84\u5b9a\u6b7b\uff1a`l2d_shift[4]` \u624d\u662f\u7f29\u653e\uff0c\u4e0d\u662f [3]\u3002

## \u771f\u6e90\u94c1\u8bc1\uff08`sharecfg/ship_skin_newmainui_shift.lua`\uff09
```lua
pg.base.ship_skin_newmainui_shift[403101] = {
    skin        = 403101,
    skin_shift  = { -200, 0, 0, 1 },    -- [4]=1  \u7f29\u653e
    l2d_shift   = {    0, 0, 0, 1.3 },  -- [4]=1.3 \u7f29\u653e \u2605
    spine_shift = {    0, 0, 0, 1 },
}
\u21d2 \u6570\u7ec4\u957f\u5ea6\u56fa\u5b9a 4\uff1a[1][2]=xy \u504f\u79fb\uff0c[3]=\u7b2c\u4e09\u5206\u91cf\uff08\u5e38 0\uff09\uff0c[4]=\u7f29\u653e
```

## \u6d88\u8d39\u94fe\u9010\u5b57\uff08\u4e09\u4e2a\u6587\u4ef6\uff09
```lua
newmainmellowtheme.lua:109  slot3 = slot1.l2d_shift
newmainmellowtheme.lua:120  slot3[4]                          -- \u53d6\u7b2c 4 \u9879
mainpaintingshift.lua:8     l2dScale = Vector3(slot1[8],...)  -- \u7b2c 8 \u9879 = slot3[4]
```

## \u5224\u636e
```
S1  \u914d\u7f6e\u8868\u91cc l2d_shift \u6570\u7ec4\u957f\u5ea6 == 4
S2  \u7b2c 4 \u9879\u662f\u7f29\u653e\u503c\uff08\u975e 0\uff0c\u4e14\u4e0e [1][2] \u504f\u79fb\u91cf\u7ea7\u4e0d\u540c\uff09
S3  \u6d88\u8d39\u94fe\u4e09\u6b65\u5747\u53d6\u7b2c 4 \u9879
S4  \u9634\u6027\uff1a\u82e5\u53d6 [3] \u4f1a\u5f97\u5230 0 \u21d2 \u6a21\u578b\u7f29\u653e\u4e3a 0\uff08\u4e0d\u53ef\u80fd\uff09
```
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\azurlane-assetbundle-toolkit"
CFG = r"D:\AzurLaneLuaScripts\CN\sharecfg\ship_skin_newmainui_shift.lua"
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== \u5c3a\u5ea6\u5b57\u6bb5\u53e3\u5f84\u5b9a\u6b7b\uff08l2d_shift[4] = scale\uff09===")
    txt = io.open(CFG, encoding="utf-8", errors="replace").read()
    # S1 \u53d6\u524d N \u4e2a l2d_shift \u6570\u7ec4\uff0c\u770b\u957f\u5ea6
    blocks = re.findall(r"l2d_shift\s*=\s*\{([^}]*)\}", txt)
    lens = {}
    for b in blocks:
        n = len([x for x in b.replace("\n", " ").split(",") if x.strip()])
        lens[n] = lens.get(n, 0) + 1
    rec("S1 l2d_shift \u6570\u7ec4\u957f\u5ea6\u6052\u4e3a 4", list(lens.keys()) == [4],
        "\u957f\u5ea6\u5206\u5e03=%s\uff08\u5171 %d \u4e2a\u6761\u76ee\uff09" % (lens, len(blocks)))
    # S2 \u7b2c 4 \u9879\u662f\u7f29\u653e\uff1a\u7edf\u8ba1\u7b2c4\u9879\u975e0 \u4e14\u7b2c3\u9879\u591a\u4e3a0
    v4 = []; v3 = []
    for b in blocks:
        parts = [x.strip() for x in b.replace("\n", " ").split(",") if x.strip()]
        if len(parts) == 4:
            try:
                v3.append(float(parts[2])); v4.append(float(parts[3]))
            except Exception:
                pass
    nz4 = sum(1 for x in v4 if abs(x) > 1e-9)
    nz3 = sum(1 for x in v3 if abs(x) > 1e-9)
    rec("S2 \u7b2c 4 \u9879\u662f\u7f29\u653e\u503c\uff08\u666e\u904d\u975e 0\uff09", len(v4) > 0 and nz4 > len(v4) * 0.5,
        "\u7b2c4\u9879\u975e0: %d/%d\uff1b\u7b2c3\u9879\u975e0: %d/%d" % (nz4, len(v4), nz3, len(v3)))
    # S3 \u6d88\u8d39\u94fe
    th = io.open(os.path.join(r"D:\AzurLaneLuaScripts\CN", "view", "newmain", "theme", "newmainmellowtheme.lua"),
                 encoding="utf-8", errors="replace").read()
    sh = io.open(os.path.join(r"D:\AzurLaneLuaScripts\CN", "view", "newmain", "theme", "mainpaintingshift.lua"),
                 encoding="utf-8", errors="replace").read()
    s3 = bool(re.search(r"slot3\[4\]", th)) and bool(re.search(r"l2dScale\s*=\s*Vector3\(slot1\[8\]", sh))
    rec("S3 \u6d88\u8d39\u94fe\u4e09\u6b65\u5747\u53d6\u7b2c 4 \u9879", s3,
        "theme:slot3[4]=%s  shift:slot1[8]=%s" % (bool(re.search(r"slot3\[4\]", th)), bool(re.search(r"l2dScale\s*=\s*Vector3\(slot1\[8\]", sh))))
    # S4 \u9634\u6027
    rec("S4 \u9634\u6027\uff1a\u53d6 [3] \u4f1a\u5f97 0 \u21d2 \u7f29\u653e\u4e3a 0", nz3 == 0 and nz4 > 0,
        "\u7b2c3\u9879\u5168\u4e3a0=%s\uff08\u82e5\u5f53\u7f29\u653e\u4f1a\u5f52\u96f6\uff09\uff0c\u7b2c4\u9879\u6709\u975e0=%s" % (nz3 == 0, nz4 > 0))
    print()
    print("\u2605 \u7ed3\u8bba\uff1a\u4efb\u52a1\u6587\u672c\u300c\u6709\u6548\u7f29\u653e = l2d_shift[3] \u00d7 live2d_offset[4]\u300d\u4e2d")
    print("  \u7684 l2d_shift[3] \u5e94\u4e3a **l2d_shift[4]**\uff08\u6570\u7ec4\u56fa\u5b9a 4 \u9879\uff0c\u7b2c 4 \u9879\u624d\u662f\u7f29\u653e\uff09")
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "scale_index.json")
    io.open(out, "w", encoding="utf-8").write(__import__("json").dumps(
        {"rows": ROWS, "lens": lens, "nz3": nz3, "nz4": nz4, "total": len(v4)}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())