# -*- coding: utf-8 -*-
"""真实页面诊断：为什么 MoveCamera 的 splitCalib 两端 la==lb。

在页面里同步做：
  set MoveCamera=-1 → core.update() → 读参数值 + 633 顶点
  set MoveCamera=+1 → core.update() → 读参数值 + 633 顶点
看：① 参数值是否真的变了 ② 633 顶点是否跟着变。

若参数没变 → setParameterValueById 对 MoveCamera 无效（名字/句柄问题）
若参数变了但顶点没变 → 633 不受 MoveCamera 驱动（兜底选错遮罩）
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
  const out = {};
  const core = window.__l2CoreRef ? window.__l2CoreRef() : null;
  if (!core) return JSON.stringify({err:'NO_CORE'});
  out.coreType = typeof core;

  // 试两种设值方式
  function setVal(pid, v) {
    const r = {};
    try { r.byId = core.setParameterValueById(pid, v); } catch(e){ r.byIdErr = String(e); }
    const idx = core.getParameterIndex ? core.getParameterIndex(pid) : -1;
    r.idx = idx;
    if (idx >= 0) try { core.setParameterValueByIndex(idx, v); r.byIdx='ok'; }
      catch(e){ r.byIdxErr = String(e); }
    return r;
  }
  function snap() {
    const idx = core.getParameterIndex ? core.getParameterIndex('MoveCamera') : -1;
    const pv = idx>=0 ? core.getParameterValueByIndex(idx) : null;
    // 633 顶点
    let v633 = null;
    try { const p = core.getDrawableVertexPositions(633);
          if (p && p.length>=8) v633 = [p[0],p[1],p[2],p[3]].map(x=>+x.toFixed(3)); }
    catch(e){ v633 = 'ERR '+String(e); }
    let v632 = null;
    try { const p = core.getDrawableVertexPositions(632);
          if (p && p.length>=8) v632 = [p[0],p[1]].map(x=>+x.toFixed(3)); }
    catch(e){}
    try { core.update(); } catch(e){}
    return {param: pv, v632, v633};
  }

  out.setMinus1 = setVal('MoveCamera', -1);
  out.snapMinus1 = snap();
  out.setPlus1 = setVal('MoveCamera', 1);
  out.snapPlus1 = snap();

  // 直接按索引设（绕开 byId）
  const idx = core.getParameterIndex('MoveCamera');
  if (idx>=0) {
    core.setParameterValueByIndex(idx, -1); core.update();
    out.idxSnapMinus1 = snap();
    core.setParameterValueByIndex(idx, 1); core.update();
    out.idxSnapPlus1 = snap();
  }
  return JSON.stringify(out);
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="mc")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)") == "function":
                print("ready t=%d" % (i + 1))
                break
        pg.ev(r"""(() => { const t=document.getElementById('mTabs');
          const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');
          if(e) e.click(); return 1; })()""")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'") == "y":
                print("core ready t=%d" % (i + 1))
                break
        raw = pg.ev(PROBE)
        try:
            j = json.loads(raw)
            print("\n", json.dumps(j, ensure_ascii=False, indent=2))
        except Exception:
            print("RAW:", raw)
    finally:
        pg.close()


if __name__ == "__main__":
    main()