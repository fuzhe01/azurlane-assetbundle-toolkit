# -*- coding: utf-8 -*-
"""ougen_8 分屏机制截图对比：MoveCamera 三档 vs Param373 三档。

产出 6 张缩略图（≤1024 长边 / ≤200KB），拼成一张对照图，供人工判断：
  哪一组参数真正产生「左右画面占比变化」。

用法：py -3 scripts/diag/poc_ougen8_shots.py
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
OUT = os.path.join(ROOT, ".diag", "cubism_fw", "ougen8")

CASES = [
    ("MoveCamera", [-1, 0, 1]),
    ("Param373", [0, 10, 20]),
]


def grab(pg):
    raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
    return base64.b64decode(raw["data"])


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="oshot")
    shots = []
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

        for pname, values in CASES:
            idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(pname))
            print("\n--- %s idx=%s ---" % (pname, idx))
            if str(idx) in ("-1", "None", ""):
                print("  !! 参数不存在，跳过")
                continue
            for v in values:
                pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, v))
                time.sleep(0.2)
                got = pg.ev("String(window.__pocGetIdx(%s))" % idx)
                pg.ev("String(window.__pocCoreUpdate())")
                # 让 ticker 把这一帧画出来
                time.sleep(0.35)
                png = grab(pg)
                fn = os.path.join(OUT, "%s_%s.png" % (pname, str(v).replace("-", "neg")))
                with open(fn, "wb") as f:
                    f.write(png)
                print("  v=%-4s readback=%-6s -> %s (%.0f KB)"
                      % (v, got, os.path.basename(fn), len(png) / 1024.0))
                shots.append({"param": pname, "value": v, "file": fn})
    finally:
        pg.close()

    # 拼图：2 行 × 3 列
    try:
        from PIL import Image, ImageDraw
    except Exception as e:
        print("PIL missing:", e)
        return
    imgs = []
    for s in shots:
        im = Image.open(s["file"]).convert("RGB")
        w, h = im.size
        m = max(w, h)
        if m > 560:
            k = 560.0 / m
            im = im.resize((int(w * k), int(h * k)), Image.LANCZOS)
        imgs.append((im, "%s = %s" % (s["param"], s["value"])))
    if not imgs:
        print("no shots")
        return
    cw = max(i.size[0] for i, _ in imgs)
    ch = max(i.size[1] for i, _ in imgs)
    cols = 3
    rows = (len(imgs) + cols - 1) // cols
    PAD, LBL = 6, 26
    sheet = Image.new("RGB", (cols * (cw + PAD) + PAD,
                              rows * (ch + LBL + PAD) + PAD), (24, 26, 32))
    d = ImageDraw.Draw(sheet)
    for n, (im, lbl) in enumerate(imgs):
        r, c = divmod(n, cols)
        x = PAD + c * (cw + PAD)
        y = PAD + r * (ch + LBL + PAD)
        sheet.paste(im, (x, y))
        d.text((x + 4, y + ch + 5), lbl, fill=(230, 230, 235))
    out = os.path.join(OUT, "compare.jpg")
    q = 90
    while True:
        sheet.save(out, "JPEG", quality=q)
        if os.path.getsize(out) <= 200 * 1024 or q <= 45:
            break
        q -= 8
    print("\nsheet: %s  %dx%d  %.0f KB" % (out, sheet.size[0], sheet.size[1],
                                           os.path.getsize(out) / 1024.0))


if __name__ == "__main__":
    main()