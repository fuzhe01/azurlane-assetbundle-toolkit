# -*- coding: utf-8 -*-
"""重测 ougen_8 分屏线位置：线是**斜的**，不能按竖直列找。

## 上一版为什么错
`find_split_x` 按「竖直列亮度差分」找线，报出线宽 705~838px。
看图确认：线是**从左上到右下的一条斜线**（大约 6°~12°），
竖直列差分会把整条斜线的投影都算成"边"，因此线宽被严重高估。

## 本版做法
在若干条**水平扫描线**（不同 y）上各找一次最强的水平方向差分，
得到 (y, x) 点列；对这些点做最小二乘拟合直线，得到
    斜率 k、截距 b，以及「在给定 y 处线的 x」
这才是 `splitHitAt(cx, cy)` 需要的东西（它就是按给定 cy 求 sx）。

用法：py -3 scripts/diag/measure_ougen8_band2.py
"""
import base64
import io
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

MODEL = "ougen_8"
CLIP = "idle8"
PARAM = "MoveCamera"
OUT = os.path.join(ROOT, ".diag", "cubism_fw", "ougen8_band")


def grab(pg):
    raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
    return base64.b64decode(raw["data"])


def find_line(png_bytes):
    """在 8 条水平扫描线上找最强水平差分，拟合直线。返回 (k, b, 每条线的点, 线宽)。"""
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes)).convert("L")
    w, h = im.size
    px = im.load()
    ys = [int(h * f) for f in (0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90)]
    pts = []
    widths = []
    for y in ys:
        row = [px[x, y] for x in range(w)]
        # 水平方向差分（跨线时亮度突变）
        edge = [abs(row[x + 1] - row[x]) for x in range(w - 1)]
        lo, hi = int(w * 0.08), int(w * 0.92)
        seg = edge[lo:hi]
        if not seg:
            continue
        mx = max(seg)
        xi = lo + seg.index(mx)
        mean = sum(seg) / len(seg)
        # 该处「显著边」的宽度：线本身的粗细
        thr = max(mean * 3.0, mx * 0.30)
        run = [lo + i for i, e in enumerate(seg) if e > thr]
        wid = (max(run) - min(run) + 1) if run else 0
        pts.append((y, xi, round(mx, 2)))
        widths.append(wid)

    if len(pts) < 3:
        return None
    n = len(pts)
    sy = sum(p[0] for p in pts)
    sx = sum(p[1] for p in pts)
    syy = sum(p[0] * p[0] for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    den = n * syy - sy * sy
    if den == 0:
        return None
    k = (n * sxy - sy * sx) / den
    b = (sx - k * sy) / n
    return {"k": round(k, 4), "b": round(b, 1), "pts": pts,
            "width": max(widths) if widths else 0}


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="band2")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto(%s))" % json.dumps(MODEL))
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d:
                print("loaded")
                break
        pg.ev("String(window.__pocPlay(%s))" % json.dumps(CLIP))
        time.sleep(2.0)
        pg.ev("String(window.__pocFreeze(true))")
        time.sleep(0.3)
        idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(PARAM))
        cv = json.loads(pg.ev("JSON.stringify(window.__pocCanvas())"))
        print("canvas =", cv, " param idx =", idx)

        rows = []
        for v in (-1, -0.5, 0, 0.5, 1):
            pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, v))
            time.sleep(0.15)
            got = pg.ev("String(window.__pocGetIdx(%s))" % idx)
            pg.ev("String(window.__pocCoreUpdate())")
            time.sleep(0.4)
            png = grab(pg)
            fn = os.path.join(OUT, "v2_%s.png" % str(v).replace("-", "m").replace(".", "p"))
            with open(fn, "wb") as f:
                f.write(png)
            r = find_line(png)
            if not r:
                print("  v=%-5s 线检测失败" % got)
                continue
            # 在画面中线 y 处的 x
            ym = cv["h"] / 2
            xm = r["k"] * ym + r["b"]
            rows.append({"v": v, "readback": got, "k": r["k"], "b": r["b"],
                         "x_at_mid": round(xm, 1), "width": r["width"], "pts": r["pts"]})
            print("  v=%-5s 斜率 k=%-7s 截距 b=%-7s 中线处 x=%-7s 线宽≈%s px"
                  % (got, r["k"], r["b"], round(xm, 1), r["width"]))
            print("        扫描点: %s" % r["pts"][:5])

        if len(rows) >= 2:
            xs = [r["x_at_mid"] for r in rows]
            print()
            print("=== 行程（画面中线 y=%.0f 处）===" % (cv["h"] / 2))
            print("  MoveCamera -1 → +1 : x 从 %.0f 到 %.0f，行程 %.0f px"
                  % (min(xs), max(xs), max(xs) - min(xs)))
            print("  画布宽 %d px，占 %.0f%%" % (cv["w"], (max(xs) - min(xs)) / cv["w"] * 100))
            steps = [round(abs(xs[i + 1] - xs[i]), 1) for i in range(len(xs) - 1)]
            print("  每 0.5 参数单位位移 : %s px" % steps)
            wid = [r["width"] for r in rows if r["width"]]
            print("  线宽 : %s px" % wid)
            print()
            print("=== band 建议 ===")
            print("  线宽最大值 %d px ⇒ 只取线中心的话 band 取线宽的 1/4 左右" % max(wid))
            print("  但 band 还要小于「相邻判定区中心间距」，否则抢点击")
            print("  feiteliekaer_4 参考：线宽 225 / band 18（比例 0.08）")
            print("  按同比例 ⇒ band ≈ %d" % max(16, int(max(wid) * 0.08)))

        out = os.path.join(OUT, "band2_result.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"canvas": cv, "rows": rows}, f, ensure_ascii=False, indent=2)
        print()
        print("written:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()