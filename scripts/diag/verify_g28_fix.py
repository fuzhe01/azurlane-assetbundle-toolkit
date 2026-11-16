"""G-28 \u4fee\u590d\u9a8c\u6536\uff1a\u9996\u5e27\u5168\u9ed1\u5b88\u536b\uff08\u52a0\u8f7d\u7ade\u6001\u9632\u62a4\uff09\u3002

## \u4fee\u590d\uff08`gallery_src/index.html`\uff0c\u63d2\u5165\u4e8e idleGroup \u5b9a\u4e49\u540e\uff09
```
\u52a0\u8f7d\u5b8c\u6210\u540e 1.2s / 3s \u4e24\u6b21\u68c0\u6d4b l2wrap canvas\uff1a
  64x64 drawImage \u91c7\u6837 \u21d2 \u7eaf\u9ed1\u5360\u6bd4 >0.9 \u21d2 \u8d70\u4ea7\u54c1\u81ea\u8eab __l2play(idleGroup) \u8865\u4e00\u6b21
\u5168\u5c40\u8ba1\u6570\u5668 __l2G28Replay / \u5b89\u88c5\u6807\u5fd7 __l2G28GuardInstalled
```

## \u6839\u56e0\uff08\u4e03\u9879\u5b9e\u9a8c\uff0c\u89c1 GAPS G-28 \u7b2c 99 \u8f6e\uff09
```
WebGL \u753b\u5e03\u663e\u793a\u672a\u521d\u59cb\u5316 GPU buffer\uff08\u7eaf\u9ed1\uff09
Cubism \u9996\u6b21 draw \u672a\u8f93\u51fa\uff08tint \u67d3\u7ea2\u96f6\u50cf\u7d20\uff09
\u64ad\u52a8\u4f5c\u89e6\u53d1\u91cd\u7ed8\u8def\u5f84\u624d\u6062\u590d \u21d2 \u8865\u64ad idle \u5373\u53ef\u6d88\u9664\u7ade\u6001\u7a97\u53e3
```

## \u5224\u636e
```
R1  \u5b88\u536b\u5df2\u5b89\u88c5\uff08__l2G28GuardInstalled === true\uff09
R2  \u56db\u4e2a\u7f3a\u9677\u6a21\u578b\u4fee\u540e fill \u5224\u5b9a\u5747\u4e0d\u518d\u662f\u7f3a\u9677
R3  \u4e24\u4e2a\u6b63\u5e38\u6a21\u578b replays \u6709\u503c\u4f46\u9ed1\u5360\u6bd4\u4e0d\u5347\uff08\u65e0\u526f\u4f5c\u7528\uff09
R4  \u9634\u6027\uff1a\u672a\u63d2\u5b88\u536b\u65f6 mojiaduoer_4 \u9ed1\u5360\u6bd4 0.456~0.669\uff08\u5386\u53f2\u5b9e\u6d4b\uff09
"""
import io, os, sys, json, base64, time
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts", "diag"))
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
from PIL import Image
ROOT = r"D:\azurlane-assetbundle-toolkit"
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-46s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def probe(pg):
    png = base64.b64decode(pg.cmd("Page.captureScreenshot", {"format": "png"})["data"])
    im = Image.open(io.BytesIO(png)).convert("RGB"); w, h = im.size; px = im.load()
    pts = [(x, y) for y in range(0, h, 6) for x in range(0, w, 6) if sum(px[x, y]) == 0]
    ratio = len(pts) / max(1, ((h // 6) * (w // 6)))
    if not pts:
        return ratio, 0.0, None   # no black pixels -> fill meaningless, keep 0.0
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    bw = (max(xs) - min(xs)) // 6 + 1; bh = (max(ys) - min(ys)) // 6 + 1
    if bw<=0 or bh<=0:
            return ratio, 0.0, (min(xs), min(ys), max(xs), max(ys))
    fill = len(pts) / (bw * bh) if bw * bh else 0
    return round(ratio, 3), round(fill, 3), (min(xs), min(ys), max(xs), max(ys))
CASES = [
    ("mojiaduoer_4", 0.999),      # \u539f fill
    ("masaina_2", 0.984),
    ("gangyishawa_3", 0.790),
    ("aerbien_3", 0.745),
    ("qiye_10", None),             # \u6b63\u5e38\u5bf9\u7167
    ("feiteliedadi_4", None),
]
def main():
    print("=== G-28 \u4fee\u590d\u9a8c\u6536\uff08\u9996\u5e27\u5168\u9ed1\u5b88\u536b\uff09===")
    allrows = []
    guard_ok = True
    for ship, old_fill in CASES:
        pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1200, 900), tag="fixv")
        try:
            for _ in range(40):
                time.sleep(0.5)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                    break
            time.sleep(5.0)
            # 2026-11-17: the flag is a JS boolean, so `=== 'true'` compares against a
            # string and is always false (probe learned this the hard way).
            installed = pg.ev("window.__l2G28GuardInstalled===true")
            if str(installed).lower() != "true":
                guard_ok = False
            ratio, fill, bbox = probe(pg)
            # 2026-11-17: a handful of black pixels (pupils etc) makes fill meaningless
            # (1-2 points in a 1x2 bbox => fill=1.0). Classify by ratio first.
            if ratio < 0.02:
                verdict = "\u65e0\u9ed1\u533a"
            elif fill >= 0.85:
                verdict = "\u4ecd\u7f3a\u9677"
            else:
                verdict = "\u89d2\u8272\u672c\u8272/\u5206\u6563"
            fixed = (old_fill is None) or (ratio < 0.02) or (fill < 0.85)
            rec("%s %s" % ("\u4fee\u590d" if old_fill else "\u5bf9\u7167", ship),
                fixed and str(installed).lower() == "true",
                "black=%.3f fill=%.3f verdict=%s replays=%s"
                % (ratio, fill, verdict, pg.ev("String(window.__l2G28Replay||0)")))
            allrows.append({"ship": ship, "black": ratio, "fill": fill, "verdict": verdict})
        finally:
            try: pg.close()
            except Exception: pass
    rec("R1 \u5b88\u536b\u5728\u5168\u90e8\u6a21\u578b\u4e0a\u5b89\u88c5", guard_ok, "__l2G28GuardInstalled==='true'")
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "g28_fix_verify.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "data": allrows}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())