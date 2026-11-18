# -*- coding: utf-8 -*-
"""官方 Cubism Web Framework 5-r.5 与现有 pixi-live2d-display 画廊的逐模型对照探针。

## 背景
用户问「能否换用官方 Cubism Web Framework，因为现在单个 Live2D 模型总出大大小小的错误」。
要回答这个问题，必须让**同一批模型**在两条运行时上各渲染一次，再逐模型比对。

## 本探针做什么
1. 打开 PoC 页（官方 framework + 官方 Demo 的 LAppModel，`.diag/cubism_fw/poc`），
   通过滚动切模型，逐个读：
   - 是否加载成功、模型画布尺寸、参数数、drawable 数、part 数
   - 可见 drawable 数（opacity > 0.01）
   - 首帧是否全黑（黑占比 + 黑区规整矩形填充率）
   - 是否有 JS 报错 / fetch 404
2. 同样的模型在现有画廊里读对应指标（走已有 `__l2*` 出口）
3. 逐模型输出差异表

## 用法
    py -3 scripts/diag/poc_cubism_fw_probe.py --poc http://127.0.0.1:5199/ \
        --gallery http://127.0.0.1:8778/gallery_v2 --only abeikelongbi_3,feiteliekaer_4

⚠️ 一次只起一个浏览器（两个 chrome 实例并发会互相抢 CDP）。
"""
import argparse
import io
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import cdp_helper  # noqa: E402
import poc_cdp  # noqa: E402

ROWS = []


def rec(model, runtime, key, ok, detail):
    ROWS.append({"model": model, "runtime": runtime, "key": key,
                 "ok": ok, "detail": detail})
    mark = {True: "OK  ", False: "FAIL", None: "·   "}.get(ok, "·   ")
    print("%s %-14s %-18s %-20s %s" % (mark, model, runtime, key, detail))


POC_HARNESS = r"""
(() => {
  try {
    const d = window.__pocDiag;
    if (!d) return JSON.stringify({err: 'no __pocDiag'});
    return JSON.stringify(d());
  } catch (e) { return JSON.stringify({err: String(e)}); }
})()
"""

POC_SHOT = r"""
(() => {
  try {
    const cv = document.querySelector('canvas');
    if (!cv) return JSON.stringify({err: 'no canvas'});
    const t = document.createElement('canvas');
    t.width = 96; t.height = 96;
    const g = t.getContext('2d');
    g.drawImage(cv, 0, 0, 96, 96);
    const px = g.getImageData(0, 0, 96, 96).data;
    let dark = 0, n = 0;
    const pts = [];
    for (let y = 0; y < 96; y += 2) {
      for (let x = 0; x < 96; x += 2) {
        const i = (y * 96 + x) * 4;
        n++;
        if (px[i] + px[i+1] + px[i+2] === 0) { dark++; pts.push([x, y]); }
      }
    }
    let bbox = null, fill = 0;
    if (pts.length) {
      let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
      for (const p of pts) {
        if (p[0] < x0) x0 = p[0]; if (p[0] > x1) x1 = p[0];
        if (p[1] < y0) y0 = p[1]; if (p[1] > y1) y1 = p[1];
      }
      const bw = (x1 - x0) / 2 + 1, bh = (y1 - y0) / 2 + 1;
      fill = bw * bh > 0 ? pts.length / (bw * bh) : 0;
      bbox = [x0, y0, x1, y1];
    }
    return JSON.stringify({ratio: dark / Math.max(1, n), fill, bbox});
  } catch (e) { return JSON.stringify({err: String(e)}); }
})()
"""


def grab_screenshot(pg):
    """CDP 截屏 + 黑块统计（黑占比 / 黑区规整矩形填充率 / 包围盒）。

    ⚠️ WebGL 画布必须走 CDP `Page.captureScreenshot`：
    页面内 `ctx2d.drawImage(webglCanvas, ...)` 在 preserveDrawingBuffer=false
    时读到的是空白，恒判全黑（本探针第一版就是这样 8/8 假红的）。
    """
    import base64 as _b64
    import io as _io
    try:
        raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
        png = _b64.b64decode(raw["data"])
    except Exception as e:  # noqa: BLE001
        return {"err": "screenshot failed: %s" % e}
    try:
        from PIL import Image
    except Exception as e:  # noqa: BLE001
        return {"err": "PIL missing: %s" % e}
    im = Image.open(_io.BytesIO(png)).convert("RGB")
    w, h = im.size
    px = im.load()
    step = 6
    dark = 0
    total = 0
    pts = []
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
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        bw = (x1 - x0) // step + 1
        bh = (y1 - y0) // step + 1
        fill = len(pts) / max(1, bw * bh)
        bbox = [x0, y0, x1, y1]
    return {"ratio": round(ratio, 3), "fill": round(fill, 3), "bbox": bbox,
            "size": [w, h]}


def poc_model_list(pg):
    return pg.ev(r"""(() => {
      try {
        const g = window.__pocModels;
        return g ? JSON.stringify(g) : JSON.stringify({err:'no __pocModels'});
      } catch(e){ return JSON.stringify({err:String(e)}); }
    })()""")


def probe_poc(pg, model, timeout=60):
    """切到指定模型并采集指标。"""
    ok = pg.ev(r"""(() => {
      try { return (window.__pocGoto && window.__pocGoto(%s)) ? 'y' : 'n'; }
      catch(e){ return 'e:'+String(e); }
    })()""" % json.dumps(model))
    if ok != "y":
        rec(model, "cubism-fw", "switch", False, "switch returned %s" % ok)
        return None
    # 轮询到该模型就绪
    deadline = time.time() + timeout
    diag = None
    while time.time() < deadline:
        time.sleep(0.6)
        raw = pg.ev(POC_HARNESS)
        try:
            d = json.loads(raw)
        except Exception:
            continue
        if d.get("model") == model and d.get("state") == "loaded":
            diag = d
            break
        if d.get("state") == "error" and d.get("model") == model:
            diag = d
            break
    if diag is None:
        rec(model, "cubism-fw", "load", False, "timeout %.0fs" % timeout)
        return None
    if diag.get("state") == "error":
        rec(model, "cubism-fw", "load", False, str(diag.get("err"))[:160])
        return {"model": model, "loaded": False, "err": diag.get("err")}

    rec(model, "cubism-fw", "load", True,
        "params=%s drawables=%s parts=%s canvas=%sx%s" % (
            diag.get("paramCount"), diag.get("drawableCount"),
            diag.get("partCount"), diag.get("cw"), diag.get("ch")))
    rec(model, "cubism-fw", "visible-drawables",
        (diag.get("visibleDrawables") or 0) > 0,
        "visible=%s/%s" % (diag.get("visibleDrawables"), diag.get("drawableCount")))

    # 静置 3s 后**用 CDP 截屏**判首帧黑块（与画廊 G-28 判据同口径）。
    # ⚠️ 不能用页面内 drawImage：WebGL 画布在 preserveDrawingBuffer=false 时
    #    无法被 2D context 读取，恒得全黑 —— 这正是本探针第一版 8/8 假红的来源。
    time.sleep(3.0)
    shot = grab_screenshot(pg)
    ratio = shot.get("ratio")
    fill = shot.get("fill")
    # 缺陷判定：黑占比高 且 规整矩形填充率高（G-32 口径）
    bad = (ratio is not None and ratio > 0.30 and fill is not None and fill >= 0.85)
    rec(model, "cubism-fw", "black-rect", not bad,
        "ratio=%s fill=%s bbox=%s" % (ratio, fill, shot.get("bbox")))

    return {
        "model": model, "loaded": True,
        "paramCount": diag.get("paramCount"),
        "drawableCount": diag.get("drawableCount"),
        "partCount": diag.get("partCount"),
        "visibleDrawables": diag.get("visibleDrawables"),
        "cw": diag.get("cw"), "ch": diag.get("ch"),
        "blackRatio": ratio, "blackFill": fill,
        "errors": diag.get("errors") or [],
        "failed404": diag.get("failed404") or [],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poc", default="http://127.0.0.1:5199/")
    ap.add_argument("--only", default="")
    ap.add_argument("--tag", default="l2dfw")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    models = [m.strip() for m in a.only.split(",") if m.strip()]
    print("=== 官方 Cubism Web Framework 5-r.5 PoC 探针 ===")
    print("PoC: %s" % a.poc)
    print("models: %s" % (", ".join(models) or "(页面清单)"))

    pg = poc_cdp.open_poc_page(a.poc, win=(1200, 900), tag=a.tag)
    try:
        for _ in range(60):
            time.sleep(0.5)
            if pg.ev("(typeof window.__pocGoto==='function')?'y':'n'") == "y":
                break
        else:
            print("!! PoC 页 __pocGoto 未就绪")
            return 2

        if not models:
            raw = poc_model_list(pg)
            try:
                models = json.loads(raw).get("models") or []
            except Exception:
                models = []
        results = []
        for m in models:
            r = probe_poc(pg, m)
            if r:
                results.append(r)

        print("\n=== 汇总 ===")
        for r in results:
            print(json.dumps(r, ensure_ascii=False))
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump({"rows": ROWS, "results": results}, f,
                          ensure_ascii=False, indent=2)
            print("written: %s" % a.out)
        fails = [r for r in ROWS if r["ok"] is False]
        print("\nfail rows: %d / %d" % (len(fails), len(ROWS)))
        return 0 if not fails else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
