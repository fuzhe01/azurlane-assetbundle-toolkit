# -*- coding: utf-8 -*-
"""PoC：核对 Param373 是否存在于 core 参数表，并列出分屏相关参数。"""
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

JS = r"""
(() => {
  const cm = window.__pocCore();
  if (!cm) return JSON.stringify({err:'no core'});
  const n = cm.getParameterCount();
  const all = [];
  for (let i = 0; i < n; i++) {
    let nm = '';
    try { const id = cm.getParameterId(i); nm = (id && id.getString) ? id.getString().s : ''; }
    catch (e) { nm = ''; }
    all.push(nm);
  }
  const hit = all.map((v,i)=>[i,v]).filter(p => /touch_drag|Box|split|Split/i.test(p[1]));
  return JSON.stringify({
    count: n,
    hasTD28: all.indexOf("touch_drag28"),
    matched: hit.slice(0, 30),
    sample: all.slice(0, 12)
  });
})()
"""


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", tag="p373")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto(%s))" % json.dumps("feiteliekaer_4")))
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d:
                print("loaded t=%.1fs" % ((i + 1) * 0.6))
                break
        raw = pg.ev(JS)
        j = json.loads(raw)
        print("\nparamCount =", j.get("count"))
        print("touch_drag28 索引 =", j.get("has373"), " (-1 = 不存在)")
        print("名字含 373/Box/split/FanMeng 的:", j.get("matched"))
        print("前 12 个参数名:", j.get("sample"))
    finally:
        pg.close()


if __name__ == "__main__":
    main()

