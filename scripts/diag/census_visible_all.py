"""\u5168\u5e93\u53ef\u89c1\u95ee\u9898\u666e\u67e5\uff08G-28 \u4fee\u590d\u540e\u7684\u300c\u5269\u4f59\u53ef\u89c1\u95ee\u9898\u300d\u6e05\u5355\uff09\u3002

## \u4e3a\u4ec0\u4e48\u73b0\u5728\u80fd\u8dd1
```
\u7528\u6237\u7684\u95e8\u63a7\uff1a\u300c\u6211\u4eb2\u81ea\u786e\u8ba4\u5df2\u7ecf\u6ca1\u6709\u66f4\u591a\u53ef\u89c1\u95ee\u9898\u540e\u518d\u8dd1\u5168\u5e93\u6279\u91cf\u56de\u5f52\u300d\u3002
\u8981\u786e\u8ba4\u300c\u6ca1\u6709\u66f4\u591a\u53ef\u89c1\u95ee\u9898\u300d\u9700\u8981\u5b8c\u6574\u6e05\u5355 \u2192 \u672c\u666e\u67e5\u5c31\u662f\u8fd9\u4efd\u6e05\u5355\u7684\u751f\u4ea7\u8005\u3002
\u5b83\u4e0d\u662f 59 \u5c42\u6279\u91cf\u56de\u5f52\uff08\u90a3\u4ecd\u7559\u5230\u6700\u540e\uff09\uff0c\u662f\u5355\u4e00\u805a\u7126\u68c0\u67e5\u3002
```

## \u65b9\u6cd5
```
\u6bcf\u6a21\u578b\uff1a\u52a0\u8f7d \u2192 \u7b49 5s\uff08\u5b88\u536a\u6709\u65f6\u95f4 replay\uff09\u2192 \u622a\u56fe \u2192
  black \u5360\u6bd4\uff08\u5168\u56fe\u91c7\u6837\uff09+ fill\uff08\u9ed1\u533a\u5916\u63a5\u6846\u586b\u5145\u7387\uff09
\u5224\u5b9a\uff1aratio<0.02 = \u65e0\u9ed1\u533a\uff1bratio>=0.05 \u4e14 fill>=0.85 = \u89c4\u6574\u77e9\u5f62\u7f3a\u9677\uff08\u5b88\u536a\u672a\u6108\uff09
              fill<0.85 = \u89d2\u8272\u672c\u8272\uff08\u975e\u7f3a\u9677\uff09
```

## \u8f93\u51fa
```
\u5168\u91cf\u6e05\u5355 + \u5206\u7c7b + \u6bcf\u6a21\u578b replays \u8ba1\u6570\uff08\u5b88\u536a\u662f\u5426\u89e6\u53d1\uff09
\u843d\u76d8 .diag/census_visible_all.json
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
def analyze(png):
    im = Image.open(io.BytesIO(png)).convert("RGB"); w, h = im.size; px = im.load()
    pts = []
    total = 0
    for y in range(0, h, 6):
        for x in range(0, w, 6):
            total += 1
            if sum(px[x, y]) == 0:
                pts.append((x, y))
    ratio = len(pts) / max(1, total)
    if not pts or ratio < 0.02:
        return round(ratio, 4), None, 0
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    bw = (max(xs) - min(xs)) // 6 + 1; bh = (max(ys) - min(ys)) // 6 + 1
    fill = len(pts) / (bw * bh) if bw * bh else 0
    return round(ratio, 4), round(fill, 3), len(pts)
def main():
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    models = sorted(m for m, mr in cfg.items() if isinstance(mr, list) and len(mr) > 0)
    print("=== \u5168\u5e93\u53ef\u89c1\u95ee\u9898\u666e\u67e5\uff08%d \u6a21\u578b\uff09===" % len(models))
    sys.stdout.flush()
    results = []
    errs = 0
    for i, ship in enumerate(models, 1):
        pg = None
        try:
            pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1000, 760), tag="cvall")
            ok = False
            for _ in range(40):
                time.sleep(0.5)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                    ok = True; break
            if not ok:
                errs += 1; results.append({"ship": ship, "err": "not-ready"}); continue
            time.sleep(5.0)
            shot = base64.b64decode(pg.cmd("Page.captureScreenshot", {"format": "png"})["data"])
            ratio, fill, npts = analyze(shot)
            replays = pg.ev("String(window.__l2G28Replay||0)")
            if ratio < 0.02:
                klass = "\u65e0\u9ed1\u533a"
            elif fill is not None and fill >= 0.85:
                klass = "\u89c4\u6574\u77e9\u5f62\u7f3a\u9677\uff08\u5b88\u536a\u672a\u6108\uff09"
            else:
                klass = "\u89d2\u8272\u672c\u8272/\u5206\u6563"
            results.append({"ship": ship, "black": ratio, "fill": fill, "class": klass,
                            "replays": replays})
            if klass.startswith("\u89c4\u6574"):
                print("  [%d/%d] %-20s black=%.3f fill=%s  <-- \u7f3a\u9677\u672a\u6108" % (i, len(models), ship, ratio, fill))
        except Exception as e:
            errs += 1
            results.append({"ship": ship, "err": str(e)[:80]})
        finally:
            try:
                if pg: pg.close()
            except Exception: pass
        if i % 20 == 0:
            print("  ...%d/%d" % (i, len(models))); sys.stdout.flush()
    defects = [r for r in results if r.get("class", "").startswith("\u89c4\u6574")]
    charonly = [r for r in results if r.get("class") == "\u89d2\u8272\u672c\u8272/\u5206\u6563"]
    print()
    print("=== \u6c47\u603b ===")
    print("  \u6a21\u578b %d\uff1a\u65e0\u9ed1\u533a %d\uff0c\u89d2\u8272\u672c\u8272 %d\uff0c**\u89c4\u6574\u77e9\u5f62\u7f3a\u9677\uff08\u5b88\u536a\u672a\u6108\uff09%d**\uff0c\u9519\u8bef %d"
          % (len(models), sum(1 for r in results if r.get("class") == "\u65e0\u9ed1\u533a"),
             len(charonly), len(defects), errs))
    for d in defects:
        print("   \u2192 %-20s black=%.3f fill=%s replays=%s" % (d["ship"], d["black"], d["fill"], d["replays"]))
    out = os.path.join(ROOT, ".diag", "census_visible_all.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"total": len(models), "defects": [d["ship"] for d in defects],
         "results": results, "errs": errs}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0
if __name__ == "__main__":
    sys.exit(main())