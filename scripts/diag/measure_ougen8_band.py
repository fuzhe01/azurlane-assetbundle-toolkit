# -*- coding: utf-8 -*-
"""修 ougen_8 前的量化：MoveCamera 的分屏线在屏幕上走多远、band 该设多少。

## 为什么先量
页面 `splitHitAt` 的命中判据是「|点击 x − 线 x| ≤ band」。
band 太小 ⇒ 点不中线；太大 ⇒ 抢走邻近判定区的点击（这正是 2026-11-02 注释掉它的原因）。

`feiteliekaer_4` 用 band=18，它的线宽约 225px。
`ougen_8` 换到 `MoveCamera` 后线的形态完全不同（整幅画面平移），必须重新量。

## 量什么
1. MoveCamera 在 lo/hi 两档时，分割线（画面左右两块的分界）在屏幕上的 x
2. 拖动全行程对应多少像素
3. 线本身的视觉宽度（决定 band 下限）

用法：py -3 scripts/diag/measure_ougen8_band.py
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


def find_split_x(png_bytes):
    """找画面中「左右两块的分界 x」。

    分屏线的特征是：一条**近竖直**的、两侧统计差异最大的列。
    做法：对每一列算「该列上下半区的亮度差」的绝对值，取最大者。
    更稳：算相邻列的差分总量（竖直边强度），取峰值。
    """
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes)).convert("L")
    w, h = im.size
    px = im.load()
    # 列内平均亮度
    col = []
    for x in range(w):
        s = 0
        n = 0
        for y in range(0, h, 4):
            s += px[x, y]
            n += 1
        col.append(s / max(1, n))
    # 相邻列差分（竖直边强度）
    edge = [abs(col[x + 1] - col[x]) for x in range(w - 1)]
    # 只看中间 80%，避开画布边缘的 letterbox
    lo, hi = int(w * 0.10), int(w * 0.90)
    seg = edge[lo:hi]
    if not seg:
        return None, 0.0
    mx = max(seg)
    xi = lo + seg.index(mx)
    # 边强度显著高于均值的宽度（线宽估计）
    mean = sum(seg) / len(seg)
    strong = [lo + i for i, e in enumerate(seg) if e > max(mean * 3, mx * 0.35)]
    width = (max(strong) - min(strong) + 1) if strong else 0
    return xi, width, round(mx, 2), round(mean, 2)


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="band")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto(%s))" % json.dumps(MODEL)))
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d:
                print("loaded")
                break
        print("play =>", pg.ev("String(window.__pocPlay(%s))" % json.dumps(CLIP)))
        time.sleep(2.0)
        print("freeze =>", pg.ev("String(window.__pocFreeze(true))"))
        time.sleep(0.3)

        idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(PARAM))
        print("param %s idx=%s" % (PARAM, idx))
        cv = json.loads(pg.ev("JSON.stringify(window.__pocCanvas())"))
        print("canvas =", cv)

        rows = []
        for v in (-1, -0.5, 0, 0.5, 1):
            pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, v))
            time.sleep(0.15)
            got = pg.ev("String(window.__pocGetIdx(%s))" % idx)
            pg.ev("String(window.__pocCoreUpdate())")
            time.sleep(0.4)
            png = grab(pg)
            fn = os.path.join(OUT, "mc_%s.png" % str(v).replace("-", "m").replace(".", "p"))
            with open(fn, "wb") as f:
                f.write(png)
            res = find_split_x(png)
            sx, width, peak, mean = (res + (None,))[:4] if len(res) == 3 else (res[0], res[1], res[2], None)
            rows.append({"v": v, "readback": got, "split_x": sx, "width": width})
            print("  v=%-5s readback=%-7s 分割线 x=%-6s 线宽≈%-4s 边强峰值=%s"
                  % (v, got, sx, width, peak))

        # 行程
        xs = [r["split_x"] for r in rows if r["split_x"] is not None]
        print()
        if len(xs) >= 2:
            span = max(xs) - min(xs)
            print("=== 全行程 ===")
            print("  MoveCamera -1 → +1 : 分割线从 x=%d 移到 x=%d，行程 %d px"
                  % (min(xs), max(xs), span))
            print("  画布宽 = %s px（占 %.0f%%）" % (cv.get("w"), span / cv.get("w") * 100))
            # 单步位移（相邻档之间）
            steps = []
            for i in range(len(rows) - 1):
                a, b = rows[i]["split_x"], rows[i + 1]["split_x"]
                if a is not None and b is not None:
                    steps.append(abs(b - a))
            if steps:
                print("  每 0.5 参数单位的位移 : %s px" % steps)
            wid = [r["width"] for r in rows if r["width"]]
            if wid:
                print("  线宽估计 : %s px" % wid)
                print()
                print("=== band 建议 ===")
                print("  线本身宽 %d px ⇒ band 至少要 ≥ 半宽+手指容差" % max(wid))
                print("  参考 feiteliekaer_4: 线宽 225px, band=18（只取线中心）")
                print("  建议 band = %d" % max(20, min(60, int(max(wid) * 0.45))))

        out = os.path.join(OUT, "band_result.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"canvas": cv, "rows": rows}, f, ensure_ascii=False, indent=2)
        print()
        print("written:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()