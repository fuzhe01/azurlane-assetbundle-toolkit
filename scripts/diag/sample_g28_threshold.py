"""G-28 \u9608\u503c\u5b9a\u91cf\uff1a\u5c0f\u6837\u672c\uff0812 \u4e2a\uff09\u540c\u65f6\u91cf\u300c\u9876\u70b9\u8d8a\u754c\u500d\u6570\u300d\u4e0e\u300c\u9ed1\u5757\u300d\u3002

## \u4e3a\u4ec0\u4e48\u4e0d\u8dd1\u5168\u5e93
```
\u76ee\u6807\u8981\u6c42\u5168\u5e93\u7559\u5230\u7528\u6237\u4eb2\u81ea\u786e\u8ba4\u540e\u3002
\u4f46 G-28 \u9608\u503c\u53ea\u5dee\u300c\u66f4\u591a\u6837\u672c\u300d\uff0c12 \u4e2a\u5c31\u80fd\u628a 39~76 \u533a\u95f4\u6536\u7a84\u4e00\u5927\u534a\u3002
```

## \u5224\u636e
```
T1  \u6bcf\u4e2a\u6837\u672c\u90fd\u80fd\u53d6\u5230\uff1a\u753b\u5e03\u5bbd\u3001\u6700\u5927\u8d8a\u754c\u500d\u6570\u3001\u9ed1\u5757\u5360\u6bd4
T2  \u5b58\u5728\u300c\u8d8a\u754c\u5927\u4f46\u4e0d\u9ed1\u300d\u7684\u6837\u672c \u21d2 \u8bc1\u660e\u8d8a\u754c\u4e0d\u662f\u5145\u5206\u6761\u4ef6
T3  \u5b58\u5728\u300c\u9ed1\u4f46\u8d8a\u754c\u5c0f\u300d\u7684\u6837\u672c \u21d2 \u8bc1\u660e\u8d8a\u754c\u4e0d\u662f\u5fc5\u8981\u6761\u4ef6
     \uff08T2/T3 \u4efb\u4e00\u6210\u7acb\u90fd\u4f1a\u63a8\u7ffb\u300c\u8d8a\u754c\u2192\u9ed1\u5757\u300d\u7684\u56e0\u679c\u5047\u8bbe\uff09
T4  \u7ed9\u51fa\u9608\u503c\u533a\u95f4\u4e0b\u754c = \u6700\u5927\u7684\u300c\u4e0d\u9ed1\u300d\u8d8a\u754c\u503c\uff0c\u4e0a\u754c = \u6700\u5c0f\u7684\u300c\u9ed1\u300d\u8d8c\u754c\u503c
```
"""
import io, os, sys, json, base64, time, random
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts", "diag"))
sys.path.insert(0, os.path.join(r"D:\azurlane-assetbundle-toolkit", "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
from PIL import Image
ROOT = r"D:\azurlane-assetbundle-toolkit"
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
N = int(os.environ.get("SAMPLE_N", "12"))
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-44s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def blackratio(png):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size; px = im.load()
    n = b = 0
    for y in range(60, min(810, h), 10):
        for x in range(310, min(1330, w), 10):
            n += 1
            if sum(px[x, y]) == 0: b += 1
    return b / n if n else 0.0
JS_EXT = """(()=>{try{const c=window.__l2CoreRef();
  const n=c.getDrawableCount(); const cw=c.getCanvasWidth();
  let mx=0, over50=0, over10=0;
  for(let i=0;i<n;i++){
    if(c.getDrawableOpacity(i)<=0.05) continue;
    const vc=c.getDrawableVertexCount(i); if(vc<3) continue;
    const vp=c.getDrawableVertexPositions(i);
    let m=0;
    for(let k=0;k<vc;k++){const X=Math.abs(vp[k*2]),Y=Math.abs(vp[k*2+1]);
      if(X>m)m=X; if(Y>m)m=Y;}
    const e=m/cw;
    if(e>mx)mx=e;
    if(e>50)over50++; else if(e>10)over10++;
  }
  return JSON.stringify({cw:+cw.toFixed(1),maxExt:+mx.toFixed(1),over10,over50});}catch(e){return 'EXC '+e}})()"""
def main():
    print("=== G-28 \u9608\u503c\u5b9a\u91cf\uff08\u5c0f\u6837\u672c %d\uff09===" % N)
    cfg = json.load(io.open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"), encoding="utf-8"))
    models = [m for m, mr in cfg.items() if isinstance(mr, list) and len(mr) > 20]
    random.seed(9116)
    sample = random.sample(models, min(N, len(models)))
    # \u5f3a\u5236\u52a0\u5165\u5df2\u77e5\u4e24\u4e2a\u951a\u70b9
    for k in ("mojiaduoer_4", "jianwu_2"):
        if k in models and k not in sample: sample.append(k)
    data = []
    for ship in sample:
        pg = cdp_helper.open_page(BASE + "?ship=" + ship, win=(1000, 760), tag="thr")
        try:
            ok = False
            for _ in range(40):
                time.sleep(0.6)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                    ok = True; break
            if not ok: continue
            time.sleep(2.5)
            d = pg.ev(JS_EXT)
            if not isinstance(d, str) or not d.startswith("{"): continue
            j = json.loads(d)
            png = base64.b64decode(pg.cmd("Page.captureScreenshot", {"format": "png"})["data"])
            data.append({"ship": ship, "cw": j["cw"], "maxExt": j["maxExt"],
                         "over10": j["over10"], "over50": j["over50"],
                         "black": round(blackratio(png), 3)})
        except Exception:
            pass
        finally:
            try: pg.close()
            except Exception: pass
    rec("T1 \u6bcf\u4e2a\u6837\u672c\u90fd\u53d6\u5230\u4e09\u9879\u6570\u636e", len(data) >= N,
        "\u6210\u529f %d / \u62bd\u6837 %d" % (len(data), len(sample)))
    # \u5206\u7ec4
    black = [x for x in data if x["black"] > 0.5]
    clean = [x for x in data if x["black"] <= 0.5]
    rec("T2 \u5b58\u5728\u300c\u8d8a\u754c\u5927\u4f46\u4e0d\u9ed1\u300d\u7684\u6837\u672c",
        any(x["maxExt"] > 30 for x in clean),
        "\u4e0d\u9ed1\u7ec4\u6700\u5927\u8d8a\u754c=%s" % (max([x["maxExt"] for x in clean]) if clean else None))
    rec("T3 \u5b58\u5728\u300c\u9ed1\u4f46\u8d8a\u754c\u5c0f\u300d\u7684\u6837\u672c",
        any(x["maxExt"] < 10 for x in black),
        "\u9ed1\u7ec4\u6700\u5c0f\u8d8a\u754c=%s" % (min([x["maxExt"] for x in black]) if black else None))
    lo = max([x["maxExt"] for x in clean], default=None)
    hi = min([x["maxExt"] for x in black], default=None)
    rec("T4 \u9608\u503c\u533a\u95f4", True,
        "\u4e0b\u754c(\u4e0d\u9ed1\u6700\u5927)=%s  \u4e0a\u754c(\u9ed1\u6700\u5c0f)=%s  \u9ed1\u6837\u672c\u6570=%d/%d"
        % (lo, hi, len(black), len(data)))
    print()
    print("  %-20s %-8s %-8s %-8s %-8s" % ("model", "cw", "maxExt", "over50", "black"))
    for x in sorted(data, key=lambda z: -z["maxExt"]):
        print("  %-20s %-8s %-8s %-8s %-8s" % (x["ship"], x["cw"], x["maxExt"], x["over50"], x["black"]))
    print(); print("=" * 78)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, len(ROWS) - n_ok - n_bad))
    out = os.path.join(ROOT, ".diag", "g28_threshold.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        {"rows": ROWS, "data": data, "lo": lo, "hi": hi}, ensure_ascii=False, indent=1))
    print("  saved: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())