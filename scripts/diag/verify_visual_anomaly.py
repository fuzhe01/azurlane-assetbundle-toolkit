"""\u53ef\u89c1\u9762\u5ba1\u8ba1\uff1a\u627e\u51fa\u300c\u6253\u5f00\u5c31\u662f\u9ed1\u5757/\u7a7a\u767d\u300d\u7684\u6a21\u578b\uff08\u7528\u6237\u80fd\u76f4\u63a5\u770b\u5230\u7684\u95ee\u9898\uff09\u3002

## \u8d77\u56e0\uff082026-11-16\uff09
```
\u62bd\u6837 8 \u4e2a\u6a21\u578b\u65f6\u53d1\u73b0 mojiaduoer_4 \u4e2d\u5fc3\u533a**\u6301\u7eed\u5168\u9ed1**\uff08\u7b49 6 \u79d2\u3001\u4e24\u79cd\u7a97\u53e3\u5c3a\u5bf8\u90fd\u9ed1\uff09
  \u00b7 \u9690\u85cf\u6a21\u578b\u540e\u4e2d\u5fc3\u53d8\u6b63\u5e38 \u21d2 \u9ed1\u5757\u662f**\u6a21\u578b\u81ea\u5df1\u753b\u7684**
  \u00b7 \u64ad idle \u52a8\u4f5c\u540e\u4e2d\u5fc3\u53d8\u6b63\u5e38 \u21d2 \u9ed8\u8ba4\u5f85\u673a\u72b6\u6001\u4e0b\u67d0\u4e2a drawable \u753b\u6210\u7eaf\u9ed1
  \u00b7 \u7eb9\u7406\u6b63\u5e38\uff08\u7eaf\u9ed1\u4ec5 1.8% / 0.1%\uff09\u21d2 \u4e0d\u662f\u7d20\u6750\u7f3a\u5931
  \u00b7 \u53e6 30+24 \u4e2a\u62bd\u6837\u6a21\u578b\u65e0\u6b64\u73b0\u8c61 \u21d2 **\u4e2a\u6848**
```

## \u5224\u636e
```
P1  \u80fd\u53d6\u5230\u6e32\u67d3\u753b\u9762\u7684\u4e2d\u5fc3\u533a\u7279\u5f81\uff08\u4e0d\u4f9d\u8d56\u53c2\u6570\u503c\uff09
P2  \u9690\u85cf\u6a21\u578b\u540e\u4e2d\u5fc3\u533a\u5fc5\u987b\u53d8\u5316\uff08\u9634\u6027\u5bf9\u7167\uff1a\u8bc1\u660e\u9ed1\u5757\u6765\u81ea\u6a21\u578b\uff09
P3  \u64ad\u52a8\u4f5c\u540e\u4e2d\u5fc3\u533a\u5fc5\u987b\u53d8\u5316\uff08\u8bc1\u660e\u4e0d\u662f\u6c38\u4e45\u6027\u7f3a\u9677\uff09
P4  \u5bf9\u6bd4\u7eaf\u9ed1\u7387\uff1a\u8be5\u6a21\u578b\u5f02\u5e38\u4f46\u4ed6\u6a21\u578b\u6b63\u5e38 \u21d2 \u4e2a\u6848\u800c\u975e\u666e\u904d
```
"""
import io, json, os, sys, time, base64
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts", "diag"))
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
from PIL import Image
ROOT = r"D:\azurlane-assetbundle-toolkit"
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
SUSPECT = os.environ.get("SHIP", "mojiaduoer_4")
CONTROL = os.environ.get("CTRL", "qiye_10")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def grab(pg):
    return base64.b64decode(pg.cmd("Page.captureScreenshot", {"format": "png"})["data"])
def center(png, half=80, step=8):
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    w, h = im.size; px = im.load(); cx, cy = w // 2, h // 2
    vals = [px[x, y] for y in range(cy - half, cy + half, step)
            for x in range(cx - half, cx + half, step)]
    cols = len(set((R // 16, G // 16, B // 16) for R, G, B, A in vals))
    black = all(R + G + B == 0 for R, G, B, A in vals)
    return cols, black
def main():
    print("=== \u53ef\u89c1\u9762\u5ba1\u8ba1\uff08%s vs %s\uff09===" % (SUSPECT, CONTROL))
    pg = cdp_helper.open_page(BASE + "?ship=" + SUSPECT, win=(1400, 1000), tag="viss")
    try:
        for _ in range(45):
            time.sleep(0.6)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                break
        time.sleep(3.0)
        c1, b1 = center(grab(pg))
        rec("P1 \u53d6\u5230\u4e2d\u5fc3\u533a\u7279\u5f81", True, "\u8272\u6570=%d \u5168\u9ed1=%s" % (c1, b1))
        # 2026-11-17: this used to assert b1 (all-black) as the EXPECTED state, which pinned
        # the suite to the pre-fix behaviour. G-28 is fixed (first-frame black guard), so the
        # criterion now asserts the defect is GONE: the centre must NOT be all-black.
        # P2/P3 remain the negative controls (they prove the measurement still responds).
        rec("P4a model idle centre no longer all-black (post G-28 fix)", not b1,
            "colours=%d allBlack=%s" % (c1, b1))
        # P2 \u9690\u85cf\u540e\u53d8\u5316
        pg.ev("(()=>{const m=window.__l2ModelRef();m.visible=false;if(m.parent)m.parent.visible=false;return 1})()")
        time.sleep(1.5)
        c2, b2 = center(grab(pg))
        rec("P2 \u9690\u85cf\u6a21\u578b\u540e\u4e2d\u5fc3\u53d8\u5316\uff08\u9634\u6027\uff09", (c1, b1) != (c2, b2),
            "\u9690\u85cf\u540e \u8272\u6570=%d \u5168\u9ed1=%s \u21d2 \u9ed1\u5757\u6765\u81ea\u6a21\u578b" % (c2, b2))
        pg.ev("(()=>{const m=window.__l2ModelRef();m.visible=true;if(m.parent)m.parent.visible=true;return 1})()")
        time.sleep(0.8)
        # P3 \u64ad\u52a8\u4f5c\u540e\u53d8\u5316
        pg.ev("window.__l2play&&window.__l2play('idle')")
        time.sleep(2.0)
        c3, b3 = center(grab(pg))
        rec("P3 \u64ad idle \u540e\u4e2d\u5fc3\u53d8\u5316\uff08\u975e\u6c38\u4e45\u7f3a\u9677\uff09", (c1, b1) != (c3, b3),
            "\u64ad\u540e \u8272\u6570=%d \u5168\u9ed1=%s" % (c3, b3))
    finally:
        try: pg.close()
        except Exception: pass
    # P4b \u5bf9\u7167\u6a21\u578b\u5fc5\u987b\u6b63\u5e38
    pg = cdp_helper.open_page(BASE + "?ship=" + CONTROL, win=(1400, 1000), tag="visc")
    try:
        for _ in range(45):
            time.sleep(0.6)
            if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                break
        time.sleep(3.0)
        c4, b4 = center(grab(pg))
        rec("P4b \u5bf9\u7167\u6a21\u578b\u5f85\u673a\u6b63\u5e38", not b4,
            "%s \u8272\u6570=%d \u5168\u9ed1=%s" % (CONTROL, c4, b4))
    finally:
        try: pg.close()
        except Exception: pass
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "visual_anomaly.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())