# -*- coding: utf-8 -*-
"""G-19 定案实验：官方 framework 下 feiteliekaer_4 在 touch_drag28 三档的可视结果。

## 要回答的问题（GAPS.md:170）
「游戏里 ArtMesh26 在 -30 档是否也裁在画布中心（x≈524）？」
—— 即「两个画面并存」到底是游戏本来的样子，还是本项目渲染缺陷。

## 为什么这个实验能定案
官方 framework 是与本项目**完全独立**的第二实现（同一份 Cubism Core，
但渲染/遮罩/shaders 全来自 Live2D 官方）。若它表现出同样形态，
则该形态来自**模型数据本身**，不是本项目 bug。

## 三档对照（GAPS.md:173 的我方数据）
    -30 档：我方 ArtMesh26 屏幕 x = 221..519
      0 档：我方 41..338
    +30 档：我方 -557..-259（跑出画布）

用法：py -3 scripts/diag/poc_g19_steps.py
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

MODEL = "feiteliekaer_4"
CLIP = "idle17"
DRAW_IDX = 845
PARAM = "touch_drag28"   # feiteliekaer_4 的分屏参数（Param373 是 ougen_8 的）
STEPS = [-30, 0, 30]
OUT_DIR = os.path.join(ROOT, ".diag", "cubism_fw")

# 我方数据（GAPS.md:173），用于并排对照
OURS = {-30: (221, 519), 0: (41, 338), 30: (-557, -259)}


def shot_metrics(pg):
    raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
    png = base64.b64decode(raw["data"])
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    px = im.load()
    dark = 0
    total = 0
    pts = []
    step = 6
    for y in range(0, h, step):
        for x in range(0, w, step):
            total += 1
            r, g, b = px[x, y]
            if r + g + b == 0:
                dark += 1
                pts.append((x, y))
    ratio = dark / max(1, total)
    fill = 0.0
    if pts:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        bw = (x1 - x0) // step + 1
        bh = (y1 - y0) // step + 1
        fill = len(pts) / max(1, bw * bh)
    # 中线亮块
    y_mid = h // 2
    line = []
    for x in range(0, w, 4):
        r, g, b = px[x, y_mid]
        line.append((r + g + b) / 3.0)
    bright = [1 if v > 20.0 else 0 for v in line]
    runs, cur, cnt = [], bright[0], 1
    for v in bright[1:]:
        if v == cur:
            cnt += 1
        else:
            runs.append((cur, cnt))
            cur, cnt = v, 1
    runs.append((cur, cnt))
    minrun = max(3, int(len(bright) * 0.05))
    big = [(v, c) for v, c in runs if c >= minrun]
    return {"ratio": round(ratio, 3), "fill": round(fill, 3),
            "brightBlocks": sum(1 for v, c in big if v == 1),
            "size": [w, h], "_png": png}


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="g19s")
    results = []
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto(%s))" % json.dumps(MODEL)))
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d:
                print("loaded t=%.1fs" % ((i + 1) * 0.6))
                break

        print("play =>", pg.ev("String(window.__pocPlay(%s))" % json.dumps(CLIP)))
        P_IDX = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(PARAM))
        print("param %s => idx %s" % (PARAM, P_IDX))
        time.sleep(2.0)

        for v in STEPS:
            print("\n--- %s = %d ---" % (PARAM, v))
            # ⚠️ 必须先冻结：官方 update() 里 loadParameters→updateMotion→saveParameters
            #    每帧把 touch_drag28 写回曲线值，且 stopAllMotions 之后会自动重启 idle
            #    ⇒ 不停播则「写 0 / 写 30 都读回 -30」（实测三轮才定位）
            print("  freeze =>", pg.ev("String(window.__pocFreeze(true))"))
            time.sleep(0.15)
            setr = pg.ev("String(window.__pocSetIdx(%s, %d))" % (P_IDX, v))
            print("  set =>", setr)
            time.sleep(0.25)
            got = pg.ev("String(window.__pocGetIdx(%s))" % P_IDX)
            print("  read back =>", got)
            # 冻结会跳过 core.update ⇒ 顶点不重算，必须手动推一次
            print("  coreUpdate =>", pg.ev("String(window.__pocCoreUpdate())"))
            time.sleep(0.1)

            info = json.loads(pg.ev("JSON.stringify(window.__pocDrawIdx(%d))" % DRAW_IDX))
            mat = json.loads(pg.ev("JSON.stringify(window.__pocMat())"))
            cv = json.loads(pg.ev("JSON.stringify(window.__pocCanvas())"))
            pts = info.get("pts") or []
            xs_sc = []
            if pts and mat.get("arr") and cv.get("w"):
                m = mat["arr"]
                cw, chh = cv["w"], cv["h"]
                for (vx, vy) in pts:
                    nx = m[0] * vx + m[4] * vy + m[12]
                    ny = m[1] * vx + m[5] * vy + m[13]
                    xs_sc.append(round((nx + 1.0) / 2.0 * cw, 1))
            scr = (min(xs_sc), max(xs_sc)) if xs_sc else None
            print("  drawable name=%s nv=%s op=%s vis=%s bbox=%s" % (
                info.get("name"), info.get("nv"), info.get("opacity"),
                info.get("visible"), info.get("bbox")))
            print("  screen-x (官方换算) = %s" % (scr,))
            print("  我方 GAPS 记录       = %s" % (OURS.get(v),))

            sm = shot_metrics(pg)
            png = sm.pop("_png")
            fn = os.path.join(OUT_DIR, "g19_param%+d.png" % v)
            with open(fn, "wb") as f:
                f.write(png)
            print("  shot: %s  black=%s fill=%s brightBlocks=%d" % (
                os.path.basename(fn), sm["ratio"], sm["fill"], sm["brightBlocks"]))

            results.append({"value": v, "readBack": got, "draw": info,
                            "screenX": scr, "ours": OURS.get(v), "shot": sm})

        print("\n=== 汇总表 ===")
        print("%-6s %-22s %-22s %-10s %-8s" % ("Param", "官方 screen-x", "我方 screen-x", "黑占比", "亮块"))
        for r in results:
            print("%-6d %-22s %-22s %-10s %-8s" % (
                r["value"], str(r["screenX"]), str(r["ours"]),
                r["shot"]["ratio"], r["shot"]["brightBlocks"]))

        out = os.path.join(OUT_DIR, "g19_steps.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("\nwritten:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()


