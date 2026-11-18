# -*- coding: utf-8 -*-
"""ougen_8 分屏机制实测：MoveCamera（真源配置）vs Param373（页面猜的）。

## 背景
用户指出：ougen_8 与 feiteliekaer_4 的分屏机制**可能不同**。
读真源 `ship_l2d.json` 后确认这个判断成立：

    ougen_8 (skin 403037)  offset_x=200  range=[-1,1]  参数名 = MoveCamera  start=0
    feiteliekaer_4 (403143) offset_x=-50  range=[-30,30] 参数名 = touch_drag28 start=-30

而页面里 ougen_8 用的是 **Param373**（真源 0 行，只存在于 moc3）。
⇒ Param373 是我们从 moc3 参数表里挑出来的，属于猜测。

本脚本用官方 framework 逐参数比对：
   A. MoveCamera：-1 / 0 / +1（真源 range）
   B. Param373：0 / 10 / 20（页面的 hi）
各自驱动哪些 drawable、位移多少。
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

SCAN_JS = r"""
(() => {
  const cm = window.__pocCore();
  if (!cm) return JSON.stringify({err:'no core'});
  const n = cm.getDrawableCount();
  const out = [];
  for (let i = 0; i < n; i++) {
    let cx = 0, cy = 0, op = 0, vis = 0;
    try {
      const v = cm.getDrawableVertexPositions(i);
      let sx = 0, sy = 0, cnt = 0;
      for (let k = 0; k + 1 < v.length; k += 2) { sx += v[k]; sy += v[k+1]; cnt++; }
      cx = cnt ? sx / cnt : 0;
      cy = cnt ? sy / cnt : 0;
      op = cm.getDrawableOpacity(i);
      vis = cm.getDrawableDynamicFlagIsVisible(i);
    } catch (e) { /* 忽略 */ }
    out.push([i, +cx.toFixed(4), +cy.toFixed(4), +op.toFixed(4), vis]);
  }
  return JSON.stringify(out);
})()
"""


def scan(pg):
    return json.loads(pg.ev(SCAN_JS))


def diff(base, other, thr=0.05):
    moved = []
    for a, b in zip(base, other):
        i, cx1, cy1, op1, v1 = a
        _, cx2, cy2, op2, v2 = b
        d = abs(cx2 - cx1) + abs(cy2 - cy1)
        dop = abs(op2 - op1)
        if d > thr or dop > thr:
            moved.append({"idx": i, "dx": round(cx2 - cx1, 3), "dy": round(cy2 - cy1, 3),
                          "op": [op1, op2], "vis": [v1, v2], "cx": [cx1, cx2]})
    moved.sort(key=lambda m: -(abs(m["dx"]) + abs(m["dy"]) + abs(m["op"][1] - m["op"][0])))
    return moved


def probe_param(pg, pname, values, tag):
    idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(pname))
    print("\n=== %s  (idx=%s) ===" % (pname, idx))
    if idx == "-1" or idx is None or str(idx) == "None":
        print("  !! 参数不存在")
        return None
    snaps = {}
    for v in values:
        pg.ev("String(window.__pocSetIdx(%s, %s))" % (idx, v))
        time.sleep(0.12)
        got = pg.ev("String(window.__pocGetIdx(%s))" % idx)
        pg.ev("String(window.__pocCoreUpdate())")
        time.sleep(0.12)
        snaps[v] = scan(pg)
        print("  v=%-4s readback=%-8s drawables=%d" % (v, got, len(snaps[v])))

    lo, hi = values[0], values[-1]
    mv = diff(snaps[lo], snaps[hi])
    print("  → %s: %s vs %s  驱动 %d 个 drawable" % (tag, lo, hi, len(mv)))
    for m in mv[:8]:
        print("     idx=%-5d dx=%+9.3f dy=%+9.3f op=%s vis=%s" % (
            m["idx"], m["dx"], m["dy"], m["op"], m["vis"]))
    return {"param": pname, "idx": int(idx), "values": values,
            "movedCount": len(mv), "moved": mv}


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="ougen")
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
        time.sleep(1.5)
        print("freeze =>", pg.ev("String(window.__pocFreeze(true))"))
        time.sleep(0.2)

        r1 = probe_param(pg, "MoveCamera", [-1, 0, 1], "真源 range")
        r2 = probe_param(pg, "Param373", [0, 10, 20], "页面用的")

        print("\n=== 结论 ===")
        if r1 and r2:
            print("MoveCamera 驱动 %d 个 | Param373 驱动 %d 个" % (
                r1["movedCount"], r2["movedCount"]))
            s1 = {m["idx"] for m in r1["moved"]}
            s2 = {m["idx"] for m in r2["moved"]}
            print("两者交集: %d 个" % len(s1 & s2))
            print("只在 MoveCamera: %d 个" % len(s1 - s2))
            print("只在 Param373   : %d 个" % len(s2 - s1))
            if len(s1 - s2) > 0 and len(s2 - s1) == 0:
                print("⇒ Param373 是 MoveCamera 驱动集的**子集**")
            elif not s2:
                print("⇒ Param373 完全不动任何 drawable")

        out = os.path.join(ROOT, ".diag", "cubism_fw", "ougen8_mech.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"MoveCamera": r1, "Param373": r2}, f, ensure_ascii=False, indent=2)
        print("\nwritten:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()
