"""264 模型可见问题「快速体检」—— G-09 的产品侧证据（小样本版）。

## 定位（与 L1 全量判据互补）
```
L1 verify_l1_conformance.py  → 构图公式自洽（数值，264 模型，约 40 分钟）
本脚本                       → 画面真的渲染出来了（像素/几何，轻量）
```
两者不同层次：公式对 ≠ 画面有内容（黑屏/空画布/整块纯色都算可见问题）。

## 为什么用纯文字指标（AGENTS.md 看图预算）
```
事故：一张 1.7MB PNG 进上下文占 76%，且之后每轮都重发。
⇒ 截图只落盘 .diag/，用 PIL 在脚本内算指标，输出几十个字。
⇒ 需要人眼确认时再 --max-kb 200 --max-edge 1024 压完看。
```

## 判据（每个模型）
```
V1  截图非空且能解码
V2  非透明包围盒面积 > 画布的 20%（不是空白/极窄条）
V3  3x3 分块平均色不全相同（不是整块纯色/黑屏）
V4  NEGATIVE：把模型隐藏后，V2/V3 应变化（证明判据真在测模型，不是测背景）
```
V4 是区分力所在：若 V2/V3 只由背景决定，隐藏模型也会照样绿。

## 用法
```
py -3 scripts/diag/verify_visual_smoke.py --limit 3      # 小样本（默认）
py -3 scripts/diag/verify_visual_smoke.py --limit 264    # 全量，需用户确认
```
"""
import argparse, base64, io, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import cdp_helper
from PIL import Image
BASE = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
OUT = os.path.join(ROOT, ".diag", "visual_smoke")
ROWS = []
def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    print("%s %-42s %s" % ({True: "\u2705", False: "\u274c", None: "\u00b7"}.get(ok, "\u00b7"), name, detail))
def metrics(png_bytes):
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    w, h = im.size
    px = im.load()
    # alpha 包围盒 + 3x3 平均色
    minx, miny, maxx, maxy = w, h, -1, -1
    cols = []
    for by in range(3):
        row = []
        for bx in range(3):
            x0, x1 = bx*w//3, (bx+1)*w//3
            y0, y1 = by*h//3, (by+1)*h//3
            r = g = b = a = n = 0
            for y in range(y0, y1, 4):
                for x in range(x0, x1, 4):
                    R, G, B, A = px[x, y]
                    r += R; g += G; b += B; a += A; n += 1
                    if A > 8:
                        minx = min(minx, x); maxx = max(maxx, x)
                        miny = min(miny, y); maxy = max(maxy, y)
            row.append((r//n, g//n, b//n, round(a/n/255, 3)))
        cols.append(row)
    bbox = 0 if maxx < minx else (maxx-minx)*(maxy-miny)/(w*h)
    flat = [c[:3] for row in cols for c in row]
    distinct = len(set(flat))
    # ★ 2026-11-15：中心区域（模型主体所在）的像素特征，供 V4 阴性对照。
    #   全局 3x3 分块几乎全由背景决定 ⇒ 隐藏模型后只差 1 色，区分力太弱。
    #   改用中心 1/2 区域的平均色 + 变化像素计数。
    cx0, cx1 = w//4, 3*w//4
    cy0, cy1 = h//4, 3*h//4
    cr = cg = cb = cn = 0
    sig = 0
    for y in range(cy0, cy1, 3):
        for x in range(cx0, cx1, 3):
            R, G, B, A = px[x, y]
            cr += R; cg += G; cb += B; cn += 1
            sig = (sig * 31 + R + G*3 + B*7) & 0xFFFFFFFF
    center = (cr//cn, cg//cn, cb//cn) if cn else (0, 0, 0)
    return {"w": w, "h": h, "bbox": round(bbox, 3),
            "distinct": distinct, "alpha": [c[3] for row in cols for c in row],
            "blocks": flat, "center": center, "sig": sig}
def shot(pg, tag):
    r = pg.cmd("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
    d = r.get("result", {}).get("data") or r.get("data")
    if not d: return None
    b = base64.b64decode(d)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, tag + ".png"), "wb").write(b)
    return b
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--preset-risk", action="store_true",
                    help="从历史出过问题的类别自动挑样本（半身偏移/_hx/分屏线/type10/16）")
    a = ap.parse_args()
    if a.preset_risk or os.environ.get("PRESET_RISK") == "1":
        # ★ 2026-11-15：从**实际目录**动态挑，不写死模型名（清单会过期）。
        LD = os.path.join(ROOT, "Output", "Live2D")
        dirs = {d.lower(): d for d in os.listdir(LD) if os.path.isdir(os.path.join(LD, d))}
        models, why = [], {}

        def pick(key, reason, want=None):
            """按 key 前缀/包含挑一个真实存在的目录；want 优先精确名。"""
            cands = []
            if want and want.lower() in dirs:
                cands.append(dirs[want.lower()])
            cands += [v for k, v in dirs.items() if key.lower() in k]
            for c in cands:
                if c not in models:
                    models.append(c); why[c] = reason; return True
            return False
        pick("lingbo", "IsLimitYPos 半身偏移名单")
        pick("_hx", "_hx 后缀（历史 26 个漏测）")
        pick("z46", "大小写不一致")
        pick("feiteliekaer_4", "分屏线 / L6 相关")
        pick("ankeleiqi_4", "type=10 进度触发")
        pick("suweiaitongmeng_3", "type=16 井字棋（C 类）")
        if os.environ.get("LIMIT"):
            a.limit = int(os.environ["LIMIT"])
        models = models[:a.limit]
        print("=== 可见问题体检【历史风险类别】%d 个样本 ===" % len(models))
        for m in models:
            print("     %-24s ← %s" % (m, why.get(m, "常规")))
    else:
        models = ["feiteliekaer_4", "aerbien_3", "ougen_8", "antu_2", "z46_3"][:a.limit]
    print("=== 可见问题快速体检（%d 个样本，纯文字指标）===" % len(models))
    for M in models:
        pg = cdp_helper.open_page(BASE + "?ship=" + M, win=(1200, 900), tag="vs")
        try:
            for _ in range(40):
                time.sleep(0.8)
                if pg.ev("(typeof window.__l2Rows==='function')?'y':'n'") == "y":
                    time.sleep(2.2); break
            b = shot(pg, M + "_on")
            if not b:
                rec("V1 %s 截图" % M, None, "captureScreenshot 无数据"); continue
            m = metrics(b)
            rec("V1 %s 截图可解码" % M, True, "%dx%d %d KB" % (m["w"], m["h"], len(b)//1024))
            rec("V2 %s 非透明包围盒>20%%" % M, m["bbox"] > 0.20,
                "bbox=%.3f" % m["bbox"])
            rec("V3 %s 分块不全同色" % M, m["distinct"] >= 3,
                "3x3 不同色=%d" % m["distinct"])
            # V4 阴性：隐藏模型
            pg.ev("(()=>{try{const m=window.__l2ModelRef();if(m){m.visible=false;window.__vsHidden=true;}}catch(e){}})()")
            # 2026-11-16: 0.6s was not always enough -- a full run showed V4 failing
            # with an IDENTICAL centre-region hash (model still on screen), while
            # setting visible=false/alpha=0 demonstrably works (verified directly:
            # screenshot 433KB -> 134KB after hide). So it is capture timing, not
            # a broken negative control. Wait until two consecutive captures match.
            b2 = None
            _prev = None
            _t0 = time.time()
            while time.time() - _t0 < 4.0:
                time.sleep(0.45)
                _cur = shot(pg, M + "_off")
                if _cur and _prev and _cur == _prev:
                    b2 = _cur
                    break
                _prev = _cur
            if b2 is None:
                b2 = _prev
            if b2:
                m2 = metrics(b2)
                # ★ 用中心区像素哈希 + 平均色差（而不是全局分块）做判据
                dc = sum(abs(a-b) for a, b in zip(m["center"], m2["center"]))
                sig_changed = (m["sig"] != m2["sig"])
                rec("V4 阴性 %s 隐藏后中心区变化" % M,
                    sig_changed and dc > 3,
                    "中心均值 %s→%s 差=%d, 像素哈希 %s→%s" %
                    (m["center"], m2["center"], dc,
                     hex(m["sig"])[:10], hex(m2["sig"])[:10]))
            else:
                rec("V4 阴性 %s" % M, None, "隐藏后截图失败")
        finally:
            try: pg.close()
            except Exception: pass
    print(); print("=" * 74)
    n_ok = sum(1 for x in ROWS if x["ok"] is True)
    n_bad = sum(1 for x in ROWS if x["ok"] is False)
    n_na = sum(1 for x in ROWS if x["ok"] is None)
    print("  pass %d / fail %d / N/A %d" % (n_ok, n_bad, n_na))
    out = os.path.join(ROOT, ".diag", "visual_smoke.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(ROWS, ensure_ascii=False, indent=1))
    print("  截图落盘: %s（不进对话上下文）" % OUT)
    print("  指标落盘: %s" % out)
    return 0 if n_bad == 0 else 1
if __name__ == "__main__":
    sys.exit(main())