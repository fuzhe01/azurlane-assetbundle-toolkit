# -*- coding: utf-8 -*-
"""PoC：验证官方 framework 下**动画真的在播**（不是只渲一张静态帧）。

判据落在载荷本身，不看状态标签（AGENTS.md DoD 6.5）：
在 3 秒窗口内高频采样全部参数值，统计「跨帧 min/max 差值 > 1e-3 的参数条数」。
> 0 = 模型在动。

用法：py -3 scripts/diag/poc_anim.py <modelKey>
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

# 在页面里装一个采样器：每帧记录参数快照
INSTALL = r"""
(() => {
  const d = window.__pocDiag;
  if (!d) return 'no diag';
  window.__pocAnim = { n: 0, min: null, max: null, ids: null, err: null };
  const st = window.__pocAnim;
  // 从 diag 拿不到 core model，改由页面新出口暴露
  if (!window.__pocCore) return 'no __pocCore';
  const tick = () => {
    try {
      const cm = window.__pocCore();
      if (!cm) { requestAnimationFrame(tick); return; }
      const n = cm.getParameterCount();
      if (!st.ids) {
        st.ids = [];
        for (let i = 0; i < n; i++) st.ids.push(cm.getParameterId(i).getString().s);
        st.min = new Array(n).fill(Infinity);
        st.max = new Array(n).fill(-Infinity);
      }
      for (let i = 0; i < n; i++) {
        const v = cm.getParameterValueByIndex(i);
        if (v < st.min[i]) st.min[i] = v;
        if (v > st.max[i]) st.max[i] = v;
      }
      st.n++;
    } catch (e) { st.err = String(e); }
    if (!st.stop) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return 'installed';
})()
"""

REPORT = r"""
(() => {
  const st = window.__pocAnim;
  if (!st || !st.ids) return JSON.stringify({err: st ? st.err : 'no sampler'});
  const moved = [];
  for (let i = 0; i < st.ids.length; i++) {
    const d = st.max[i] - st.min[i];
    if (isFinite(d) && d > 1e-3) moved.push([st.ids[i], +d.toFixed(4)]);
  }
  moved.sort((a, b) => b[1] - a[1]);
  return JSON.stringify({
    frames: st.n, params: st.ids.length, movedCount: moved.length,
    top: moved.slice(0, 12), err: st.err
  });
})()
"""


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "feiteliekaer_4"
    url = os.environ.get("POC_URL", "http://127.0.0.1:5199/")
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="anim")
    try:
        time.sleep(6)
        print("goto =>", pg.ev("String(window.__pocGoto && window.__pocGoto(%r))" % key))
        for i in range(25):
            time.sleep(1.0)
            d = pg.ev("JSON.stringify(window.__pocDiag ? window.__pocDiag() : null)")
            if d and '"state":"loaded"' in d:
                print("loaded t=%ds" % (i + 1))
                break
        print("core出口 =>", pg.ev("String(typeof window.__pocCore)"))
        print("install  =>", pg.ev(INSTALL))
        time.sleep(3.2)
        print("report   =>", pg.ev(REPORT))
        # 关掉采样器
        pg.ev("(window.__pocAnim && (window.__pocAnim.stop = true), 'stopped')")
    finally:
        pg.close()


if __name__ == "__main__":
    main()
