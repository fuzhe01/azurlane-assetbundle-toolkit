# -*- coding: utf-8 -*-
"""对照：同一模型在**现有 pixi 画廊**里的参数动态度。

与 poc_anim.py 同口径（478/203 等参数全量采样、判据 = 跨帧 min/max 差 > 1e-3 的条数），
用来回答「官方 framework 与现有实现谁在动、差多少」。

用法：py -3 scripts/diag/poc_gallery_anim.py [modelKey]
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

INSTALL = r"""
(() => {
  // 画廊现成出口：window.__l2CoreRef() → coreModel（index.html:11569 注册）
  const getCore = () => {
    try { return (typeof window.__l2CoreRef === 'function') ? window.__l2CoreRef() : null; }
    catch (e) { return null; }
  };
  const core = getCore();
  if (!core) return 'no coreModel';

  // ⚠️ 画廊 core 上没有可用的 getParameterId(i).getString()（实测抛 null），
  //    它自己的写法是 getParameterIndex(name) + getParameterValueByIndex(idx)。
  //    但有 moc3 参数表可读，就用 getParameterCount + 逐个下标读值，名从参数表拿。
  const n = core.getParameterCount();
  const vals = new Array(n).fill(0);
  window.__gAnim = { n: 0, min: new Array(n).fill(Infinity),
                     max: new Array(n).fill(-Infinity), count: n, err: null };
  const st = window.__gAnim;
  const tick = () => {
    try {
      const cm = getCore();
      if (cm) {
        for (let i = 0; i < n; i++) {
          const v = cm.getParameterValueByIndex(i);
          if (v < st.min[i]) st.min[i] = v;
          if (v > st.max[i]) st.max[i] = v;
        }
        st.n++;
      }
    } catch (e) { st.err = String(e); }
    if (!st.stop) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return 'installed n=' + n;
})()
"""

GETCORE = r"""
(() => {
  try {
    const mdl = (window.__l2Roots && window.__l2Roots()) || null;
    return 'roots:' + String(typeof mdl);
  } catch (e) { return 'err ' + String(e); }
})()
"""

REPORT = r"""
(() => {
  const st = window.__gAnim;
  if (!st || !st.count) return JSON.stringify({err: st ? st.err : 'no sampler'});
  let moved = 0, top = [];
  for (let i = 0; i < st.count; i++) {
    const d = st.max[i] - st.min[i];
    if (isFinite(d) && d > 1e-3) { moved++; if (top.length < 12) top.push([i, +d.toFixed(4)]); }
  }
  return JSON.stringify({frames: st.n, params: st.count, movedCount: moved,
                         top: top.sort((a,b)=>b[1]-a[1]), err: st.err});
})()
"""

DISCOVER = r"""
(() => {
  const out = {keys: []};
  try {
    if (window.L2) out.L2 = Object.keys(window.L2).slice(0, 20);
    if (window.__l2Roots) out.roots = String(typeof window.__l2Roots);
    out.hasCore = !!(window.L2 && window.L2.coreModel);
  } catch (e) { out.err = String(e); }
  return JSON.stringify(out);
})()
"""


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "feiteliekaer_4"
    base = os.environ.get("GALLERY_BASE", "http://127.0.0.1:8778/gallery_v2")
    url = "%s/?ship=%s" % (base, key)
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="ganim")
    try:
        # 轮询到页面就绪
        ok = False
        for i in range(90):
            time.sleep(1.0)
            v = pg.ev("String(typeof window.__l2Rows)")
            if v == "function":
                ok = True
                print("page ready t=%ds" % (i + 1))
                break
        if not ok:
            print("!! 页面未就绪; discover =>", pg.ev(DISCOVER))
            return 2
        print("discover =>", pg.ev(DISCOVER))
        # 走真实 UI 路径：页面键盘快捷键 '3' = live2d 标签（index.html:981 TAB_KEYS）
        clicked = pg.ev(r"""(() => {
          const tabs = document.getElementById('mTabs');
          if (!tabs) return 'no #mTabs';
          const el = Array.from(tabs.children).find(c => c.dataset.k === 'live2d');
          if (!el) return 'no live2d tab child';
          if (el.classList.contains('dis')) return 'tab disabled';
          el.click();
          return 'clicked:' + (el.textContent || '').trim().slice(0, 24);
        })()""")
        print("tab =>", clicked)
        for i in range(90):
            time.sleep(1.0)
            st = pg.ev(r"""(() => {
              const m = (typeof window.__l2ModelRef==='function') ? window.__l2ModelRef() : null;
              const c = (typeof window.__l2CoreRef==='function') ? window.__l2CoreRef() : null;
              return (m?'M':'') + (c?'C':'') + '|' + String(typeof window.__l2Rows);
            })()""")
            if i % 10 == 0:
                print("  poll t=%ds => %s" % (i + 1, st))
            if st and "M" in st.split("|")[0] and "C" in st.split("|")[0]:
                print("model+core ready t=%ds" % (i + 1))
                break
        else:
            print("!! 90s 内 model/core 未同时就绪")
        time.sleep(2.0)
        d = pg.ev(DISCOVER)
        print("discover2 =>", d)
        print("install =>", pg.ev(INSTALL))
        time.sleep(3.2)
        print("report  =>", pg.ev(REPORT))
        pg.ev("(window.__gAnim && (window.__gAnim.stop = true), 'stopped')")
    finally:
        pg.close()


if __name__ == "__main__":
    main()
