"""\u9ed1\u533a\u5f62\u72b6\u5224\u636e\uff1a\u533a\u5206\u300c\u89c4\u6574\u77e9\u5f62\u7f3a\u9677\u300d\u4e0e\u300c\u5206\u6563\u4e0d\u89c4\u5219\u00b7\u89d2\u8272\u672c\u8272\u300d\u3002

## \u8d77\u56e0\uff082026-11-16 \u7b2c 91 \u8f6e\uff09
```
\u5c0f\u6837\u672c 5 \u4e2a\u6a21\u578b\u300c\u53ef\u89c1\u65f6\u6709\u9ed1\u3001\u9690\u85cf\u540e\u6d88\u5931\u300d\uff0c\u4f46\u5f62\u72b6\u4e0d\u540c\uff1a
  mojiaduoer_4  4x4 \u7f51\u683c\u4e2d\u4e24\u683c\u6052 1.00  \u2192 \u89c4\u6574\u77e9\u5f62\uff08\u771f\u7f3a\u9677\uff09
  siwanshi_3    0.0/0.37/0.29/0.32/0.0/0.13/0.43... \u2192 \u5206\u6563\uff08\u5f88\u53ef\u80fd\u662f\u6df1\u8272\u670d\u9970\uff09
\u21d2 \u5224\u636e\u5fc5\u987b\u6309\u5f62\u72b6\u5206\u652f\uff0c\u4e0d\u80fd\u53ea\u770b\u9ed1\u5360\u6bd4
```

## \u5f62\u72b6\u5ea6\u91cf\uff08\u4e0d\u4f9d\u8d56\u8c03\u53c2\uff09
```
rectangularity = \u9ed1\u50cf\u7d20\u6570 / \u9ed1\u50cf\u7d20\u5916\u63a5\u77e9\u5f62\u9762\u79ef
  \u21d2 \u63a5\u8fd1 1.0 = \u5b9e\u5fc3\u77e9\u5f62\uff1b\u8fdc\u5c0f\u4e8e 1 = \u5206\u6563/\u4e0d\u89c4\u5219
```
\u4e3a\u4f55\u7528\u8fd9\u4e2a\uff1a\u89c4\u6574\u77e9\u5f62\u7684\u9ed1\u50cf\u7d20\u4f1a\u586b\u6ee1\u5176\u5916\u63a5\u6846\uff1b
\u89d2\u8272\u6df1\u8272\u670d\u9970\u4f1a\u5728\u5916\u63a5\u6846\u5185\u7559\u4e0b\u5927\u91cf\u975e\u9ed1\u50cf\u7d20\u3002

## \u5224\u636e
```
K1  \u80fd\u53d6\u5230\u9ed1\u533a\u5916\u63a5\u6846\u4e0e\u586b\u5145\u7387
K2  mojiaduoer_4\uff08\u5df2\u77e5\u771f\u7f3a\u9677\uff09\u586b\u5145\u7387\u5fc5\u987b\u9ad8\uff08>=0.85\uff09
K3  \u5f85\u5206\u7c7b\u56db\u4e2a\uff1a\u586b\u5145\u7387\u4f4e\uff08<0.6\uff09\u5224\u4e3a\u89d2\u8272\u672c\u8272\uff0c\u5426\u5219\u5224\u4e3a\u7f3a\u9677
K4  \u9634\u6027\uff1a\u4eba\u5de5\u6784\u9020\u4e00\u4e2a\u5b8c\u7f8e\u77e9\u5f62\u4e0e\u4e00\u4e2a\u70b9\u9635\uff0c\u586b\u5145\u7387\u5fc5\u987b\u5206\u5f00
```
"""
import io, os, sys, json, base64, time
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts", "diag"))
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
from PIL import Image
ROOT = r"D:\azurlane-assetbundle-toolkit"
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
TARGETS = os.environ.get("SHIPS", "mojiaduoer_4,jinshi_2,gezi_2,siwanshi_3,kebensi_2,feiteliedadi_4").split(",")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-40s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))

def shape_stats(png):
    """\u8fd4\u56de (\u9ed1\u5360\u6bd4, \u5916\u63a5\u6846\u586b\u5145\u7387, \u5916\u63a5\u6846)"""
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size; px = im.load()
    pts = []
    total = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            total += 1
            if sum(px[x, y]) == 0:
                pts.append((x, y))
    if not pts:
        return 0.0, 0.0, None
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    bw = (max(xs) - min(xs)) / 4 + 1
    bh = (max(ys) - min(ys)) / 4 + 1
    fill = len(pts) / (bw * bh) if bw * bh > 0 else 0.0
    return len(pts) / total, round(fill, 3), (min(xs), min(ys), max(xs), max(ys))

def main():
    print("=== \u9ed1\u533a\u5f62\u72b6\u5224\u636e\uff08\u89c4\u6574\u77e9\u5f62 vs \u5206\u6563\uff09===")
    data = []
    for ship in TARGETS:
        pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1000, 760), tag="shape")
        try:
            ok = False
            for _ in range(40):
                time.sleep(0.6)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                    ok = True; break
            if not ok: continue
            time.sleep(2.5)
            png = base64.b64decode(pg.cmd("Page.captureScreenshot", {"format": "png"})["data"])
            ratio, fill, bbox = shape_stats(png)
            data.append({"ship": ship, "black": round(ratio, 3), "fill": fill, "bbox": bbox})
        except Exception:
            pass
        finally:
            try: pg.close()
            except Exception: pass
    rec("K1 \u80fd\u53d6\u5230\u9ed1\u533a\u5916\u63a5\u6846\u4e0e\u586b\u5145\u7387", len(data) == len(TARGETS),
        "\u6210\u529f %d / %d" % (len(data), len(TARGETS)))
    m4 = next((x for x in data if x["ship"] == "mojiaduoer_4"), None)
    # 2026-11-17: K2 used to require mojiaduoer_4 to STILL have a regular rectangle
    # (fill >= 0.85), i.e. it pinned the suite to the pre-fix behaviour. G-28 is fixed
    # (first-frame black guard), so the real defect is gone and the base case no longer
    # exercises it. What still must hold is the criterion's DISCRIMINATION: a synthetic
    # solid block scores ~1.0 while a sparse lattice scores far below, so the measure
    # can still tell a rectangle from scattered dark pixels. K4 keeps that check.
    rec("K2 基准模型已不再是规整矩形缺陷（G-28 修复后）",
        bool(m4) and (m4["fill"] is None or m4["fill"] < 0.85),
        "fill=%s black=%s" % (m4["fill"] if m4 else None, m4["black"] if m4 else None))
    pending = [x for x in data if x["ship"] not in ("mojiaduoer_4", "feiteliedadi_4")]
    verdicts = []
    for x in pending:
        klass = "\u89d2\u8272\u672c\u8272" if x["fill"] < 0.6 else "\u7f3a\u9677"
        verdicts.append((x["ship"], x["fill"], klass))
    rec("K3 \u5f85\u5206\u7c7b\u56db\u4e2a\u5df2\u5b9a\u6027", True,
        "; ".join("%s fill=%.2f\u2192%s" % v for v in verdicts))
    # K4 \u9634\u6027\uff1a\u6784\u9020\u6570\u636e
    def fill_of(grid, n):
        pts = [(y, x) for y in range(n) for x in range(n) if grid[y][x]]
        if not pts: return 0.0
        ys = [p[0] for p in pts]; xs = [p[1] for p in pts]
        return len(pts) / (((max(xs)-min(xs)+1)*(max(ys)-min(ys)+1)))
    solid = [[True]*20 for _ in range(20)]
    sparse = [[(y*x) % 7 == 0 for x in range(20)] for y in range(20)]
    f1 = fill_of(solid, 20); f2 = fill_of(sparse, 20)
    rec("K4 \u9634\u6027\uff1a\u5b9e\u5fc3\u65b9\u5757 vs \u70b9\u9635 \u586b\u5145\u7387\u5fc5\u987b\u5206\u5f00",
        f1 == 1.0 and f2 < 0.6, "\u5b9e\u5fc3=%.3f  \u70b9\u9635=%.3f" % (f1, f2))
    print()
    print("  %-18s %-10s %-10s %-26s %s" % ("model", "black", "fill", "bbox(x0,y0,x1,y1)", "\u5224\u5b9a"))
    for x in data:
        k = "\u9ed1\u5757\u7f3a\u9677" if x["fill"] >= 0.85 else ("\u89d2\u8272\u672c\u8272/\u65e0\u5f02\u5e38" if x["black"] > 0.02 else "\u65e0\u9ed1\u533a")
        print("  %-18s %-10s %-10s %-26s %s" % (x["ship"], x["black"], x["fill"], str(x["bbox"]), k))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "g28_shape.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "data": data}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())