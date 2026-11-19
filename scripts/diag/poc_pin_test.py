# -*- coding: utf-8 -*-
"""验证：PoC 自然播放下，用定时器持续 set+update MoveCamera 能否稳定真分屏。

前面实验（probe_poc_fair）已证：
  freeze=false 时，同一 evaluate 内 set+core.update() → 顶点真变（-3.5→12.1）
  但不手动 update → 下一帧被 ticker 覆盖回呼吸值

本脚本：注入 setInterval 每 ~16ms 做 set+update，持续钉住 MoveCamera，
截图验证是否稳定双视角分屏。若可行 ⇒ 无需改 PoC 源码，直接做试玩页。
"""
import base64
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:5199/"
OUT = os.path.join(ROOT, ".diag", "cubism_fw", "pin_test")
os.makedirs(OUT, exist_ok=True)

INSTALL = r"""
(() => {
  const cm = window.__pocCore();
  if (!cm) return 'NO_CORE';
  let idx=-1;
  for(let i=0;i<cm.getParameterCount();i++){
    try{ if(cm.getParameterId(i).getString().s==='MoveCamera'){idx=i;break;} }catch(e){}
  }
  window.__pinIdx = idx;
  window.__pinVal = -1;
  if (window.__pinTimer) return 'ALREADY idx='+idx;
  window.__pinTimer = setInterval(() => {
    try {
      cm.setParameterValueByIndex(idx, window.__pinVal);
      cm.update();
    } catch(e) {}
  }, 8);
  return 'INSTALLED idx='+idx;
})()
"""


def main():
    pg = poc_cdp.open_poc_page(BASE, win=(1200, 900), tag="pin")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d and "ougen_8" in d:
                break
        pg.ev("String(window.__pocPlay('idle8'))")
        time.sleep(2.0)
        print("install:", pg.ev(INSTALL))
        time.sleep(1.0)
        for v in (-1, 0, 1):
            pg.ev("window.__pinVal = %s; 'set'" % v)
            time.sleep(0.8)
            # 读 632 顶点确认
            st = pg.ev(r"""(() => {
              const cm=window.__pocCore();
              const p=cm.getDrawableVertexPositions(632);
              const iv=cm.getParameterIndex ? null : null;
              return JSON.stringify({v632:[+p[0].toFixed(2),+p[1].toFixed(2)]});
            })()""")
            raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
            with open(os.path.join(OUT, "v%s.png" % str(v).replace("-", "m")), "wb") as f:
                f.write(base64.b64decode(raw["data"]))
            print("pin=%s => %s" % (v, st))
    finally:
        pg.close()


if __name__ == "__main__":
    main()
