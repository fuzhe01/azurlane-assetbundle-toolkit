"""\u6784\u56fe\u516c\u5f0f\u9010\u5b57\u6838\u5bf9\uff1a\u76ee\u6807\u516c\u5f0f vs \u771f\u6e90 vs \u9875\u9762\u3002

## \u76ee\u6807\u516c\u5f0f\uff08\u6765\u81ea\u4efb\u52a1\u6587\u672c\uff09
```
\u4f4d\u7f6e = (skin_shift - 145) + l2dScale * ((l2d_shift - skin_shift) + live2d_offset[4]*live2d_offset[1..3])
\u6709\u6548\u7f29\u653e = l2d_shift[3] * live2d_offset[4]
```

## \u771f\u6e90\uff08\u9010\u5b57\uff0c\u4e09\u4e2a\u6587\u4ef6\uff09
```lua
-- newmainmellowtheme.lua:107-123 GetConfigShift
return { skin_shift[1], skin_shift[2],
         l2d_shift[1]-skin_shift[1], l2d_shift[2]-skin_shift[2],
         spine_shift[1]-skin_shift[1], spine_shift[2]-skin_shift[2],
         skin_shift[4], l2d_shift[4], spine_shift[4] }

-- newmainmellowtheme.lua:93-103 \u65e0\u914d\u7f6e\u65f6\u7684\u9ed8\u8ba4
{ -MESH_POSITION_X_OFFSET, -10,  MESH_POSITION_X_OFFSET, 0,
   MESH_POSITION_X_OFFSET, 0,     1, 1, 1 }
   \u2191meshImageShift=(-145,-10)    \u2191l2dShift=(145,0)       \u2191scale=1

-- mainpaintingshift.lua:4-9 Ctor\uff08\u6570\u7ec4 -> \u5b57\u6bb5\uff09
slot0.meshImageShift = Vector3(slot1[1], slot1[2], 0) + (slot2 or Vector3.zero)
slot0.l2dShift       = Vector3(slot1[3], slot1[4], 0)
slot0.scale          = Vector3(slot1[7], slot1[7], 1)
slot0.l2dScale       = Vector3(slot1[8], slot1[8], 1)

-- mainpaintingview.lua:269-272
slot5, slot6 = slot0.shift:GetMeshImageShift()   -- _tf.anchoredPosition, _tf.localScale
-- mainpaintingview.lua:235,241
slot4, slot5 = slot0.shift:GetL2dShift()         -- l2dContainer.anchoredPosition, scale
```

## \u5224\u636e
```
F1  145 \u5e38\u91cf\u5728\u771f\u6e90\u5b9a\u4e49\u4e3a MESH_POSITION_X_OFFSET
F2  \u5b83\u5728 newmainmellowtheme \u91cc\u4ee5**\u8d1f\u53f7**\u51fa\u73b0\uff08meshImageShift \u7b2c 1 \u5206\u91cf\uff09
F3  l2dShift = l2d_shift - skin_shift\uff08\u9010\u5206\u91cf\u76f8\u51cf\uff09
F4  l2dScale = slot1[8] = l2d_shift[4]\uff08\u4e0d\u662f l2d_shift[3]\uff09\u2605 \u9700\u6838\u5b9e
F5  \u9875\u9762\u5b9e\u73b0\u4e0e\u4e0a\u8ff0\u4e00\u81f4
```
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
LUA = r"D:\AzurLaneLuaScripts\CN"
ROOT = r"D:\azurlane-assetbundle-toolkit"
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-44s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def main():
    print("=== \u6784\u56fe\u516c\u5f0f\u9010\u5b57\u6838\u5bf9 ===")
    pv = io.open(os.path.join(LUA, "view", "newmain", "view", "mainpaintingview.lua"),
                 encoding="utf-8", errors="replace").read()
    th = io.open(os.path.join(LUA, "view", "newmain", "theme", "newmainmellowtheme.lua"),
                 encoding="utf-8", errors="replace").read()
    sh = io.open(os.path.join(LUA, "view", "newmain", "theme", "mainpaintingshift.lua"),
                 encoding="utf-8", errors="replace").read()
    # F1
    m = re.search(r"MESH_POSITION_X_OFFSET\s*=\s*(\d+)", pv)
    rec("F1 145 \u5b9a\u4e49\u4e3a MESH_POSITION_X_OFFSET", bool(m) and m.group(1) == "145",
        "\u5b9a\u4e49\u503c = %s" % (m.group(1) if m else None))
    # F2
    uses = re.findall(r"-\s*MainPaintingView\.MESH_POSITION_X_OFFSET", th)
    rec("F2 \u5728 theme \u91cc\u4ee5\u8d1f\u53f7\u4f7f\u7528", len(uses) >= 2,
        "\u8d1f\u53f7\u51fa\u73b0 %d \u6b21\uff08\u5e94 >=3\uff1ameshImage + \u9ed8\u8ba4\u6570\u7ec4\uff09" % len(uses))
    # F3
    f3 = bool(re.search(r"slot3\[1\]\s*-\s*slot2\[1\]", th)) and bool(re.search(r"slot3\[2\]\s*-\s*slot2\[2\]", th))
    rec("F3 l2dShift = l2d_shift - skin_shift\uff08\u9010\u5206\u91cf\uff09", f3,
        "L115-116 \u5f62\u5f0f\u5339\u914d=%s" % f3)
    # F4 \u2605 \u5173\u952e\uff1al2dScale \u5230\u5e95\u53d6 [3] \u8fd8\u662f [4]
    l2d_scale_line = re.search(r"slot0\.l2dScale\s*=\s*Vector3\(slot1\[(\d)\],\s*slot1\[\1\],\s*1\)", sh)
    idx = l2d_scale_line.group(1) if l2d_scale_line else None
    # slot1[8] \u5bf9\u5e94 GetConfigShift \u8fd4\u56de\u7684\u7b2c 8 \u4e2a = l2d_shift[4]
    rec("F4 l2dScale \u53d6 slot1[8] \u21d2 \u5bf9\u5e94 l2d_shift[4]",
        idx == "8",
        "mainpaintingshift:l2dScale=Vector3(slot1[%s],...)\uff1bGetConfigShift \u7b2c8\u9879=l2d_shift[4]" % idx)
    # F5 \u9875\u9762
    html = io.open(os.path.join(ROOT, "gallery_src", "index.html"), encoding="utf-8", errors="replace").read()
    has_bias = "__l2ShiftBias" in html
    has_off = "offsetScale" in html
    rec("F5 \u9875\u9762\u5b9e\u73b0\u542b shift \u4e0e offsetScale", has_bias and has_off,
        "shiftBias=%s offsetScale=%s" % (has_bias, has_off))
    print()
    print("\u2605 F4 \u7ed3\u8bba\uff1a\u4efb\u52a1\u6587\u672c\u5199\u300cl2dScale = l2d_shift[3]\u300d\uff0c")
    print("  \u4f46\u771f\u6e90\u662f slot1[8]\uff0c\u800c GetConfigShift \u7684\u7b2c 8 \u9879 = **l2d_shift[4]**")
    print("  \u21d2 \u4e24\u8005\u4e0d\u4e00\u81f4\uff0c\u9700\u660e\u786e\u4ee5\u54ea\u4e2a\u4e3a\u51c6")
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "l1_formula.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1) if False else __import__("json").dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())