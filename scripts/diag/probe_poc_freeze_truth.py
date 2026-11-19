# -*- coding: utf-8 -*-
"""裁决：PoC 里 MoveCamera 驱动 632，是 freeze 造成的假象还是真的？

同一 PoC 站点，两种条件对比：
  A. freeze=true（之前实验的条件）：set MoveCamera → core.update() → 读顶点
  B. freeze=false（自然播放）：set MoveCamera → 等一帧 → 读顶点

若 A 动、B 不动 ⇒ PoC 结论是 freeze 假象，MoveCamera 在自然播放下不驱动
若 A、B 都动 ⇒ 确实是 framework 差异，需继续查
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

BASE = "http://127.0.0.1:5199/"

PROBE = r"""
(() => {
  const cm = window.__pocCore();
  if (!cm) return JSON.stringify({err:'NO_CORE'});
  // ★ getParameterIndex('MoveCamera') 返回 count（找不到）；
  //   必须自遍历 getParameterId(i).getString().s 匹配（poc_ougen8_mech.py 同款）
  let idx=-1;
  for(let i=0;i<cm.getParameterCount();i++){
    try{ const s=cm.getParameterId(i).getString().s; if(s==='MoveCamera'){idx=i;break;} }catch(e){}
  }
  function v632(){ const p=cm.getDrawableVertexPositions(632);
    return [+p[0].toFixed(3), +p[1].toFixed(3)]; }
  const out={idx, byName:cm.getParameterIndex('MoveCamera')};
  if(idx<0) return JSON.stringify(out);
  cm.setParameterValueByIndex(idx,-1); cm.update(); out.minus1=v632();
  cm.setParameterValueByIndex(idx,1);  cm.update(); out.plus1=v632();
  return JSON.stringify(out);
})()
"""


def main():
    pg = poc_cdp.open_poc_page(BASE, win=(1200, 900), tag="fz")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        # ★ 必须等 diag.model == ougen_8 且 loaded；只看 state 会读到上一模型的残留
        ok = False
        for i in range(40):
            time.sleep(0.6)
            d = json.loads(pg.ev("JSON.stringify(window.__pocDiag())"))
            if d.get("model") == "ougen_8" and d.get("state") == "loaded":
                print("loaded ougen_8, params =", d.get("paramCount"))
                ok = True
                break
        if not ok:
            print("!! ougen_8 未加载")
            return
        pg.ev("String(window.__pocPlay('idle8'))")
        time.sleep(2.0)

        print("--- A: freeze=true ---")
        print("freeze:", pg.ev("String(window.__pocFreeze(true))"))
        time.sleep(0.3)
        print(pg.ev(PROBE))

        print("\n--- B: freeze=false（自然播放）---")
        print("freeze:", pg.ev("String(window.__pocFreeze(false))"))
        time.sleep(0.5)
        # 自然播放下设值后不手动 update，等 ticker 自己跑（同样自遍历找 idx）
        FIND = "(()=>{const c=window.__pocCore();for(let i=0;i<c.getParameterCount();i++){try{if(c.getParameterId(i).getString().s==='MoveCamera')return i;}catch(e){}}return -1})()"
        idx2 = pg.ev(FIND)
        print("  natural idx =", idx2)
        pg.ev("(()=>{const c=window.__pocCore();c.setParameterValueByIndex(%s,-1);return 1})()" % idx2)
        time.sleep(0.5)
        a = pg.ev("JSON.stringify(window.__pocCore().getDrawableVertexPositions(632).slice(0,2))")
        pg.ev("(()=>{const c=window.__pocCore();c.setParameterValueByIndex(%s,1);return 1})()" % idx2)
        time.sleep(0.5)
        b = pg.ev("JSON.stringify(window.__pocCore().getDrawableVertexPositions(632).slice(0,2))")
        print("  -1:", a)
        print("  +1:", b)
    finally:
        pg.close()


if __name__ == "__main__":
    main()