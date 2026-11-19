# -*- coding: utf-8 -*-
"""公平对照：PoC 非 freeze 状态，设 MoveCamera 后**手动 core.update()**，顶点变不变。

之前 B 测试只设值不 update（等 ticker），不公平。
PoC 自然播放时 ticker 也在跑，和页面环境一样；
差别只在 PoC 有 __pocCore() 出口能手动 update。

若 PoC 非 freeze + 手动 update 时顶点变 ⇒ 页面差在 update 调用方式
若不变 ⇒ PoC 的驱动本来就是 freeze 假象，MoveCamera 根本不直接驱动顶点
"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:5199/"

# 先确认已 freeze=false（自然播放），然后设值+立即手动update+立即读（同一evaluate内）
JS = r"""
(() => {
  const cm=window.__pocCore();
  let idx=-1;
  for(let i=0;i<cm.getParameterCount();i++){
    try{ if(cm.getParameterId(i).getString().s==='MoveCamera'){idx=i;break;} }catch(e){}
  }
  function v632(){const p=cm.getDrawableVertexPositions(632);return [+p[0].toFixed(3),+p[1].toFixed(3)];}
  const out={idx};
  cm.setParameterValueByIndex(idx,-1); cm.update(); out.minus1=v632();
  cm.setParameterValueByIndex(idx,1);  cm.update(); out.plus1=v632();
  out.paramNow=+cm.getParameterValueByIndex(idx).toFixed(3);
  return JSON.stringify(out);
})()
"""


def main():
    pg = poc_cdp.open_poc_page(BASE, win=(1200, 900), tag="fair")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d = pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d and 'ougen_8' in d:
                break
        pg.ev("String(window.__pocPlay('idle8'))")
        time.sleep(2.0)
        for mode in ("true", "false"):
            print("\n--- freeze=%s ---" % mode)
            pg.ev("String(window.__pocFreeze(%s))" % mode)
            time.sleep(0.4)
            print(pg.ev(JS))
    finally:
        pg.close()


if __name__ == "__main__":
    main()