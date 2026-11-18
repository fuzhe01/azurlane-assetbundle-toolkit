# -*- coding: utf-8 -*-
"""G-19 用官方 Cubism Web Framework 做独立真值比对。

## 为什么能跑
G-19 卡在「游戏里 ArtMesh26 在 -30 档是否也裁在画布中心」，一直要等 3 张游戏截图。
但它真正的需求是「一条**不依赖本项目渲染实现**的第二意见」——
如果官方 framework 渲染 feiteliekaer_4 在 idle17 / ArtMesh26(-30) 下也让两个画面并存，
那「两个画面并存」就是数据/游戏本身如此，不是本项目的渲染缺陷 ⇒ G-19 可直接关闭。

## 本探针做什么
   1. PoC 里加载 feiteliekaer_4，播 idle17
   2. 读 ArtMesh26 的顶点（模型单位）+ 模型矩阵 ⇒ 换算出它在画布上的位置
   3. CDP 全屏截图，量「黑色区域 / 两块画面」的分布
   4. 与 GAPS 里记录的我方数据逐项对照

## 用法
    py -3 scripts/diag/poc_g19.py [--model feiteliekaer_4] [--clip idle17] [--shot out.png]
"""
import argparse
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

ROWS = []


def rec(name, ok, detail):
    ROWS.append({"name": name, "ok": ok, "detail": detail})
    mark = {True: "PASS", False: "FAIL", None: "----"}.get(ok, "----")
    print("%s  %-34s %s" % (mark, name, detail))


def ev_json(pg, expr, await_promise=False):
    raw = pg.ev(expr, await_promise=await_promise)
    try:
        return json.loads(raw)
    except Exception:
        return {"_raw": raw}


def shot_metrics(pg):
    """CDP 截屏 → 黑区占比 / 规整矩形填充率 / 分块亮度分布（判断是否「两块画面」）。"""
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
    bbox = None
    if pts:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        bw = (x1 - x0) // step + 1
        bh = (y1 - y0) // step + 1
        fill = len(pts) / max(1, bw * bh)
        bbox = [x0, y0, x1, y1]

    # 「两块画面」判据：沿水平中线扫，统计亮度突变（暗→亮）的次数
    y_mid = h // 2
    line = []
    for x in range(0, w, 4):
        r, g, b = px[x, y_mid]
        line.append((r + g + b) / 3.0)
    # 简单二分：亮/暗
    thr = 20.0
    bright = [1 if v > thr else 0 for v in line]
    runs = []
    cur = bright[0]
    cnt = 1
    for v in bright[1:]:
        if v == cur:
            cnt += 1
        else:
            runs.append((cur, cnt))
            cur = v
            cnt = 1
    runs.append((cur, cnt))
    # 只保留宽度 > 5% 画宽的段
    minrun = max(3, int(len(bright) * 0.05))
    big = [(v, c) for v, c in runs if c >= minrun]
    bright_blocks = sum(1 for v, c in big if v == 1)

    return {"ratio": round(ratio, 3), "fill": round(fill, 3), "bbox": bbox,
            "size": [w, h], "brightBlocksOnMidline": bright_blocks,
            "runs": big[:8], "_png": png}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="feiteliekaer_4")
    ap.add_argument("--clip", default="idle17")
    ap.add_argument("--draw", default="ArtMesh26")
    ap.add_argument("--draw-idx", type=int, default=845,
                    help="按索引定位（GAPS 记录 ArtMesh26 = idx 845）")
    ap.add_argument("--poc", default="http://127.0.0.1:5199/")
    ap.add_argument("--shot", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, ".diag", "cubism_fw", "g19_result.json"))
    a = ap.parse_args()

    print("=== G-19 官方 framework 独立比对 ===")
    print("model=%s  clip=%s  drawable=%s" % (a.model, a.clip, a.draw))
    print()

    pg = poc_cdp.open_poc_page(a.poc, win=(1200, 900), tag="g19")
    try:
        for _ in range(60):
            time.sleep(0.5)
            if pg.ev("(typeof window.__pocGoto==='function')?'y':'n'") == "y":
                break
        else:
            print("!! PoC 未就绪")
            return 2

        # 1) 加载模型
        got = pg.ev("String(window.__pocGoto && window.__pocGoto(%s))"
                    % json.dumps(a.model))
        if got != "true":
            rec("load " + a.model, False, "goto returned %s" % got)
            return 1
        loaded = False
        for i in range(40):
            time.sleep(0.6)
            d = ev_json(pg, "JSON.stringify(window.__pocDiag ? window.__pocDiag() : null)")
            if d.get("state") == "loaded":
                loaded = True
                print("loaded t=%.0fs  params=%s drawables=%s parts=%s"
                      % ((i + 1) * 0.6, d.get("paramCount"), d.get("drawableCount"),
                         d.get("partCount")))
                break
        rec("load " + a.model, loaded,
            "params=%s drawables=%s" % (d.get("paramCount"), d.get("drawableCount")) if loaded
            else "timeout state=%s" % d.get("state"))
        if not loaded:
            return 1

        # 2) 播 idle17（G-19 的目标状态）
        play = pg.ev("String(window.__pocPlay && window.__pocPlay(%s))"
                     % json.dumps(a.clip))
        rec("play " + a.clip, play.startswith("OK"), play)
        if not play.startswith("OK"):
            # 列出实际有哪些 idle 组，便于判断
            groups = ev_json(pg, r"""(() => {
              try {
                const st = window.__pocDiag();
                return JSON.stringify({note:'play failed'});
              } catch(e){ return JSON.stringify({err:String(e)}); }
            })()""")
            print("   ", groups)
        time.sleep(2.5)

        # 3) 读目标 drawable 顶点
        # ⚠️ 必须按**索引**取：名字 "ArtMesh26" 与索引 26 是两个不同的 drawable
        #    （idx26 = ArtMesh64，idx845 = ArtMesh26）—— 本轮踩过。
        info = ev_json(pg, "JSON.stringify(window.__pocDrawIdx ? window.__pocDrawIdx(%d) : null)"
                       % a.draw_idx)
        if info.get("err"):
            rec("read drawable[idx=%d]" % a.draw_idx, False, str(info.get("err")))
        else:
            rec("read drawable[idx=%d]" % a.draw_idx, True,
                "name=%s nv=%s op=%s vis=%s bbox=%s" % (
                    info.get("name"), info.get("nv"), info.get("opacity"),
                    info.get("visible"), info.get("bbox")))
            print("     pts =", info.get("pts"))

        # 4) 模型矩阵 + 画布
        mat = ev_json(pg, "JSON.stringify(window.__pocMat ? window.__pocMat() : null)")
        cv = ev_json(pg, "JSON.stringify(window.__pocCanvas ? window.__pocCanvas() : null)")
        print("     canvas =", cv)
        print("     matrix =", {k: mat.get(k) for k in ("w", "h")})

        # 用官方 draw 的同一套换算：顶点 → 画布像素
        # 官方：modelMatrix * 顶点(模型单位) → clip space，再由 viewport 映射到像素
        # 这里用简化版：ndc = matrix * [x,y,0,1]，屏幕 x = (ndc.x+1)/2 * cw
        verts_screen = None
        if not info.get("err") and mat.get("arr") and cv.get("w"):
            m = mat["arr"]
            cw, chh = cv.get("w"), cv.get("h")
            xs = []
            for (vx, vy) in info.get("pts") or []:
                # 列主序 4x4
                nx = m[0] * vx + m[4] * vy + m[12]
                ny = m[1] * vx + m[5] * vy + m[13]
                sx = (nx + 1.0) / 2.0 * cw
                sy = (1.0 - (ny + 1.0) / 2.0) * chh
                xs.append(round(sx, 1))
            if xs:
                verts_screen = [min(xs), max(xs)]
                rec("ArtMesh26 screen-x (官方换算)", None,
                    "x = %.0f .. %.0f  (画布宽 %s)" % (verts_screen[0], verts_screen[1], cw))
                print("     我方 GAPS 记录：-30 档 221..519 / 0 档 41..338 / +30 档 -557..-259")

        # 5) 截图测「两块画面」
        sm = shot_metrics(pg)
        png = sm.pop("_png")
        if a.shot:
            with open(a.shot, "wb") as f:
                f.write(png)
            print("     shot ->", a.shot)
        rec("black-region", None, "ratio=%s fill=%s bbox=%s" % (sm["ratio"], sm["fill"], sm["bbox"]))
        rec("bright-blocks-on-midline", None,
            "%d 块  runs=%s" % (sm["brightBlocksOnMidline"], sm["runs"]))

        print()
        print("=== 结论判读 ===")
        two = sm["brightBlocksOnMidline"] >= 2
        print("中线亮块数 = %d ⇒ %s" % (
            sm["brightBlocksOnMidline"],
            "**两块画面并存**（与「游戏里初始只有左边画面」不符）" if two
            else "单一画面"))

        with open(a.out, "w", encoding="utf-8") as f:
            json.dump({"model": a.model, "clip": a.clip, "drawable": a.draw,
                       "drawInfo": info, "matrix": mat, "canvas": cv,
                       "vertsScreenX": verts_screen, "shot": sm, "rows": ROWS},
                      f, ensure_ascii=False, indent=2)
        print("written:", a.out)
        return 0
    finally:
        pg.close()


if __name__ == "__main__":
    sys.exit(main())
