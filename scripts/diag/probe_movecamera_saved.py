# -*- coding: utf-8 -*-
"""决定性实验：页面里 MoveCamera 顶点不动，是不是 savedParameters 复原导致。

假设：core.update() 内部先 loadParameters() 把参数恢复成 _savedParameters 里的旧值(0)，
再算顶点 ⇒ 顶点按 0 算；之后 ticker 的 commit 又把 -1 写回参数 ⇒ 读参数是 -1 但顶点按 0。

验证：同一个 evaluate 内
  A. 只 set 参数 → core.update() → 读参数/快照/顶点
  B. set 参数 **且写 _savedParameters** → core.update() → 读参数/快照/顶点
若 B 顶点变了 → 根因确认，解法 = 让 MoveCamera 的值进快照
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
  const out = {idx};

  function v632(){ try { const p=core.getDrawableVertexPositions(632);
      return [+p[0].toFixed(3), +p[1].toFixed(3)]; } catch(e){ return String(e); } }
  function saved(){ try { const s=core._savedParameters;
      return s ? +s[idx].toFixed(3) : 'NO_SAVED'; } catch(e){ return String(e); } }

  // A: 只 set 参数
  core.setParameterValueByIndex(idx, -1);
  core.update();
  out.A = {param:+core.getParameterValueByIndex(idx).toFixed(3),
           saved:saved(), v632:v632()};

  // B: set 参数 + 写快照
  core.setParameterValueByIndex(idx, 1);
  try { core._savedParameters[idx] = 1; } catch(e) { out.savedWriteErr=String(e); }
  core.update();
  out.B = {param:+core.getParameterValueByIndex(idx).toFixed(3),
           saved:saved(), v632:v632()};

  // C: set 参数 + 写快照 + 再 update 两次
  core.setParameterValueByIndex(idx, -1);
  try { core._savedParameters[idx] = -1; } catch(e){}
  core.update(); core.update();
  out.C = {param:+core.getParameterValueByIndex(idx).toFixed(3),
           saved:saved(), v632:v632()};
  return JSON.stringify(out);
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="mc3")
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
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y":
                break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)
        raw = pg.ev(PROBE)
        print(json.dumps(json.loads(raw), ensure_ascii=False, indent=2))
    finally:
        pg.close()


if __name__ == "__main__":
    main()