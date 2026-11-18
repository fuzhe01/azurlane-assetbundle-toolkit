# -*- coding: utf-8 -*-
"""G-19 关键测量：在官方 framework 下，touch_drag28「实际驱动哪些 drawable」。

我方 GAPS 假设 touch_drag28(-30/0/+30) 会让 ArtMesh26 移到不同屏幕位置。
但实测 ArtMesh26 的顶点在三档完全不变 ⇒ 假设不成立。
本脚本改用**不依赖假设**的做法：扫全部 1651 个 drawable，
逐档比较顶点，找出「真正随 touch_drag28 移动的」那些。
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

MODEL = "feiteliekaer_4"
CLIP = "idle17"
PARAM = "touch_drag28"

# 扫描：对每个 drawable 取其顶点 x 的中心 + 不透明度 + 可见性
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
    raw = pg.ev(SCAN_JS)
    return json.loads(raw)


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200, 900), tag="g19s2")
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
        p_idx = pg.ev("String(window.__pocFindParam(%s))" % json.dumps(PARAM))
        print("param %s idx=%s" % (PARAM, p_idx))
        print("freeze =>", pg.ev("String(window.__pocFreeze(true))"))
        time.sleep(0.2)

        snaps = {}
        for v in (-30, 0, 30):
            pg.ev("String(window.__pocSetIdx(%s, %d))" % (p_idx, v))
            time.sleep(0.15)
            got = pg.ev("String(window.__pocGetIdx(%s))" % p_idx)
            pg.ev("String(window.__pocCoreUpdate())")
            time.sleep(0.15)
            snaps[v] = scan(pg)
            print("  v=%+d  readback=%s  drawables=%d" % (v, got, len(snaps[v])))

        # 比较：哪些 drawable 的顶点中心在 -30 vs +30 之间变化 > 0.05
        base = snaps[-30]
        top = snaps[30]
        moved = []
        for a, b in zip(base, top):
            i, cx1, cy1, op1, vis1 = a
            _, cx2, cy2, op2, vis2 = b
            d = abs(cx2 - cx1) + abs(cy2 - cy1)
            dop = abs(op2 - op1)
            if d > 0.05 or dop > 0.05:
                moved.append({"idx": i, "dx": round(cx2 - cx1, 4),
                              "dy": round(cy2 - cy1, 4),
                              "op": [op1, op2], "vis": [vis1, vis2],
                              "cx": [cx1, cx2]})
        moved.sort(key=lambda m: -(abs(m["dx"]) + abs(m["dy"]) + abs(m["op"][1] - m["op"][0])))
        print("\n=== touch_drag28 真正驱动的 drawable（-30 vs +30）===")
        print("count =", len(moved))
        for m in moved[:15]:
            print("  idx=%-5d dx=%+.3f dy=%+.3f op=%s vis=%s cx=%s" % (
                m["idx"], m["dx"], m["dy"], m["op"], m["vis"], m["cx"]))

        # ArtMesh26 单独确认
        a26 = [s for s in base if s[0] == 845][0]
        b26 = [s for s in top if s[0] == 845][0]
        print("\n=== idx845 (ArtMesh26) ===")
        print("  -30: cx=%.4f cy=%.4f op=%.3f vis=%d" % (a26[1], a26[2], a26[3], a26[4]))
        print("  +30: cx=%.4f cy=%.4f op=%.3f vis=%d" % (b26[1], b26[2], b26[3], b26[4]))
        print("  ⇒ 变化 dx=%+.4f dy=%+.4f" % (b26[1] - a26[1], b26[2] - a26[2]))

        out = os.path.join(ROOT, ".diag", "cubism_fw", "g19_drivers.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"moved": moved, "artMesh26": {"m30": a26, "p30": b26}}, f,
                      ensure_ascii=False, indent=2)
        print("\nwritten:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()
