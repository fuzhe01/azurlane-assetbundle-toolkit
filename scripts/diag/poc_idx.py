# -*- coding: utf-8 -*-
"""PoC：按索引读 drawable 名，核对 GAPS 里的「ArtMesh26 (idx 845)」到底指什么。"""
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
JS = r"""
(() => {
  const cm = window.__pocCore();
  if (!cm) return JSON.stringify({err: 'no core'});
  const out = { drawableCount: cm.getDrawableCount(), hits: {} };
  const probe = [0, 26, 845, 846];
  for (const i of probe) {
    try {
      const id = cm.getDrawableId(i);
      out.hits['idx' + i] = (id && id.getString) ? id.getString().s : 'n/a';
    } catch (e) { out.hits['idx' + i] = 'ERR ' + String(e); }
  }
  // 顺带：全库找名字里带 26 的
  const named = [];
  for (let i = 0; i < Math.min(cm.getDrawableCount(), 1700); i++) {
    try {
      const id = cm.getDrawableId(i);
      const nm = (id && id.getString) ? id.getString().s : '';
      if (nm && nm.indexOf('26') >= 0) named.push(i + ':' + nm);
    } catch (e) { /* 忽略 */ }
  }
  out.namedWith26 = named.slice(0, 20);
  return JSON.stringify(out);
})()
"""


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", tag="idx")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto(%s))" % json.dumps(MODEL)))
        for i in range(30):
            time.sleep(0.8)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d:
                print("loaded at t=%.1fs" % ((i + 1) * 0.8))
                break
        raw = pg.ev(JS)
        print("\n", raw)
        try:
            j = json.loads(raw)
            print("\n=== 解读 ===")
            print("drawableCount =", j.get("drawableCount"))
            for k, v in (j.get("hits") or {}).items():
                print("  %-8s => %s" % (k, v))
            print("  名字含 '26' 的:", j.get("namedWith26"))
        except Exception as e:
            print("parse err", e)
    finally:
        pg.close()


if __name__ == "__main__":
    main()
