# -*- coding: utf-8 -*-
"""最终裁决：afterMotionUpdate hook 写入后，到 model.update 之前，值是否保住。

在 hook 里：
  1. 写 MoveCamera=target
  2. 立刻读参数值（确认写入）
  3. 用 requestAnimationFrame 在下一帧的 beforeModelUpdate 读参数值（确认没被覆盖）
  4. 同时读 632 顶点

若写进去但 beforeModelUpdate 读到 0 ⇒ 被 stateApply 覆盖
若写进去且 beforeModelUpdate 读到 target 但顶点不变 ⇒ core 不响应此参数
"""
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"

HOOK = r"""
(() => {
  const im=(window.__l2ModelRef&&window.__l2ModelRef())||null;
  if(!im) return 'NO_MODEL';
  const c=im.internalModel.coreModel;
  const idx=c.getParameterIndex('MoveCamera');
  const log=[];
  window.__mcLog=log;
  window.__mcTarget=1;
  let frame=0;
  if(window.__mcHook2) return 'ALREADY';
  window.__mcHook2=true;
  im.internalModel.on('afterMotionUpdate',()=>{
    frame++;
    if(frame%60!==0) return;  // 每60帧记一次，避免刷屏
    const before=c.getParameterValueByIndex(idx);
    c.setParameterValueByIndex(idx, window.__mcTarget);
    if(c._savedParameters) c._savedParameters[idx]=window.__mcTarget;
    const after=c.getParameterValueByIndex(idx);
    const saved=c._savedParameters?c._savedParameters[idx]:null;
    log.push({stage:'afterMotionUpdate',before:+before.toFixed(3),
              after:+after.toFixed(3),saved:+saved.toFixed(3)});
    if(log.length>8) log.shift();
  });
  im.internalModel.on('beforeModelUpdate',()=>{
    if(frame%60!==0) return;
    const v=c.getParameterValueByIndex(idx);
    const p=c.getDrawableVertexPositions(632);
    log.push({stage:'beforeModelUpdate',param:+v.toFixed(3),
              v632:p?[+p[0].toFixed(3),+p[1].toFixed(3)]:null});
    if(log.length>8) log.shift();
  });
  return 'HOOKED idx='+idx;
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="fin")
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
        print("hook:", pg.ev(HOOK))
        time.sleep(6.0)
        print("log:", pg.ev("JSON.stringify(window.__mcLog)"))
    finally:
        pg.close()


if __name__ == "__main__":
    main()