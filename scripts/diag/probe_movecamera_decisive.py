# -*- coding: utf-8 -*-
"""决定性对照：真实页面里 MoveCamera=-1/+1 到底改不改 632/633 顶点。

完全对齐 PoC 的时序：set → core.update() → 读完整顶点。
输出 632/633/816/817 四个件在 ±1 下的全部 4 个顶点，一次定论。

若这里 632 会动 ⇒ 之前 probe 的读写顺序错，splitCalib 也有同类问题
若这里 632 不动 ⇒ 页面 core 与 PoC core 行为不同，需查 freeze/解绑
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

BASE = "http://127.0.0.1:8778/gallery_v2"

PROBE = r"""
(() => {
  const core = window.__l2CoreRef ? window.__l2CoreRef() : null;
  if (!core) return JSON.stringify({err:'NO_CORE'});
  const idx = core.getParameterIndex('MoveCamera');

  function verts(i){
    try { const p=core.getDrawableVertexPositions(i);
      const out=[]; for(let k=0;k<p.length && k<8;k+=2) out.push([+p[k].toFixed(3), +p[k+1].toFixed(3)]);
      return out; } catch(e){ return 'ERR '+String(e); }
  }
  function snap(){
    core.update();
    return {
      param: core.getParameterValueByIndex(idx),
      v632: verts(632), v633: verts(633), v816: verts(816), v817: verts(817)
    };
  }

  const out = {idx: idx};
  core.setParameterValueByIndex(idx, -1); out.m1 = snap();
  core.setParameterValueByIndex(idx, 1);  out.p1 = snap();
  core.setParameterValueByIndex(idx, 0);  out.zero = snap();
  return JSON.stringify(out);
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="mc2")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)") == "function":
                break
        pg.ev(r"""(() => { const t=document.getElementById('mTabs');
          const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');
          if(e) e.click(); return 1; })()""")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'") == "y":
                break
        raw = pg.ev(PROBE)
        j = json.loads(raw)
        print("param idx =", j.get("idx"))
        for tag in ("m1", "p1", "zero"):
            s = j.get(tag, {})
            print("\n--- %s (param=%s) ---" % (tag, s.get("param")))
            for key in ("v632", "v633", "v816", "v817"):
                print("  %-6s %s" % (key, s.get(key)))
        # 比较
        a, b = j.get("m1", {}), j.get("p1", {})
        print("\n=== MoveCamera -1 → +1 顶点变化 ===")
        for key in ("v632", "v633", "v816", "v817"):
            va, vb = a.get(key), b.get(key)
            if isinstance(va, list) and isinstance(vb, list) and len(va) == len(vb):
                mx = max((abs(x[0]-y[0]) + abs(x[1]-y[1])) for x, y in zip(va, vb))
                print("  %-6s 最大位移 = %.3f" % (key, mx))
            else:
                print("  %-6s 无法比较" % key)
        out = os.path.join(ROOT, ".diag", "movecamera_decisive.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump(j, f, ensure_ascii=False, indent=2)
        print("\nwritten:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()