# -*- coding: utf-8 -*-
"""关键核对：PowerCamera 是否就是当初被排除的 Param147/148/149/162。

取证链（index.html:2336-2340）原文：
   「全 582 个参数逐参数 min↔max 比对 FanMeng 顶点，只有 5 个能改它：
    Param147/148/149/162（各驱动 667 件 = 整模级相机参数，改它们整模都动）与
    Param373（只驱动 FanMeng 一件）⇒ 只有 Param373 是纯粹的「分屏占比」」

本脚本用官方 framework 核对：MoveCamera 的驱动数、以及
Param147/148/149/162 的驱动数，验证它们是不是同一个参数。
"""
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

SCAN = r"""
(() => {
  const cm = window.__pocCore();
  const n = cm.getDrawableCount();
  const out = [];
  for (let i = 0; i < n; i++) {
    let cx = 0, cy = 0;
    try {
      const v = cm.getDrawableVertexPositions(i);
      let sx = 0, sy = 0, c = 0;
      for (let k = 0; k + 1 < v.length; k += 2) { sx += v[k]; sy += v[k+1]; c++; }
      cx = c ? sx / c : 0; cy = c ? sy / c : 0;
    } catch (e) {}
    out.push([i, cx, cy]);
  }
  return JSON.stringify(out);
})()
"""

TARGETS = ["MoveCamera", "Param147", "Param148", "Param149", "Param162", "Param373"]


def scan(pg):
    return json.loads(pg.ev(SCAN))


def count_moved(a, b, thr=0.05):
    n = 0
    sample = []
    for p, q in zip(a, b):
        d = abs(q[1] - p[1]) + abs(q[2] - p[2])
        if d > thr:
            n += 1
            if len(sample) < 3:
                sample.append(p[0])
    return n, sample


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="cam")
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
        time.sleep(1.5)
        pg.ev("String(window.__pocFreeze(true))")
        time.sleep(0.2)

        # 先拿每个参数的存在性与 range
        print("\n=== 参数存在性 + range ===")
        info = {}
        for pn in TARGETS:
            idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(pn))
            if str(idx) in ("-1", "None", ""):
                print("  %-14s 不存在" % pn)
                continue
            lo = pg.ev("(()=>{const c=window.__pocCore();const i=%s;"
                       "return String(c.getParameterMinimumValue(i))})()" % idx)
            hi = pg.ev("(()=>{const c=window.__pocCore();const i=%s;"
                       "return String(c.getParameterMaximumValue(i))})()" % idx)
            info[pn] = {"idx": int(idx), "lo": float(lo), "hi": float(hi)}
            print("  %-14s idx=%-4s range=[%s, %s]" % (pn, idx, lo, hi))

        # 逐参数：min vs max 驱动数
        print("\n=== 驱动 drawable 数（min vs max 对比）===")
        results = {}
        for pn, d in info.items():
            idx = d["idx"]
            pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, d["lo"]))
            time.sleep(0.12)
            pg.ev("String(window.__pocCoreUpdate())")
            time.sleep(0.12)
            a = scan(pg)
            pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, d["hi"]))
            time.sleep(0.12)
            pg.ev("String(window.__pocCoreUpdate())")
            time.sleep(0.12)
            b = scan(pg)
            n, sample = count_moved(a, b)
            results[pn] = {"idx": idx, "range": [d["lo"], d["hi"]], "moved": n,
                           "sample": sample}
            print("  %-14s 驱动 %4d 个   range=[%s,%s]  样例=%s"
                  % (pn, n, d["lo"], d["hi"], sample))

        print("\n=== 结论 ===")
        if "MoveCamera" in results:
            mc = results["MoveCamera"]["moved"]
            same = [p for p, r in results.items()
                    if p != "MoveCamera" and r["moved"] == mc
                    and p.startswith("Param")]
            print("MoveCamera 驱动 %d 个" % mc)
            if same:
                print("⇒ 与以下参数驱动数完全相同: %s" % same)
                print("⇒ 它们很可能就是同一个机制的不同命名/别名")
            else:
                print("⇒ 没有其他参数驱动数与之相同")

        out = os.path.join(ROOT, ".diag", "cubism_fw", "ougen8_camera.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("written:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()