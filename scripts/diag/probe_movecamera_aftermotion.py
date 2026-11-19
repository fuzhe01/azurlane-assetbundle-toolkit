# -*- coding: utf-8 -*-
"""决定性实验：在 afterMotionUpdate（saveParameters 之前）直接写 MoveCamera。

帧序（vendor 5439-5453）：
  emit(afterMotionUpdate) → saveParameters() → model.update() → loadParameters()

所以只要能在 afterMotionUpdate 里把 MoveCamera 写进去，就能：
  ① 进快照（saveParameters 存它）
  ② 影响顶点（model.update 按它算）
  ③ 不被帧末 loadParameters 复原（因为快照里已经是我们的值）

本脚本：注册一个 afterMotionUpdate 监听器，每帧写 MoveCamera = 目标值，
然后截图。若画面变成上面那组（斜线分两块），证明机制可行，剩下只是接线。
"""
import base64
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
OUT = os.path.join(ROOT, ".diag", "ougen8_aftermotion")
os.makedirs(OUT, exist_ok=True)

HOOK = r"""
(() => {
  const im = (window.__l2ModelRef && window.__l2ModelRef()) || null;
  if (!im) return 'NO_MODEL';
  const core = im.internalModel && im.internalModel.coreModel;
  if (!core) return 'NO_CORE';
  const idx = core.getParameterIndex('MoveCamera');
  if (idx < 0) return 'NO_IDX';
  window.__mcTarget = 0;
  if (window.__mcHookInstalled) return 'ALREADY';
  window.__mcHookInstalled = true;
  im.internalModel.on('afterMotionUpdate', () => {
    try {
      const v = window.__mcTarget;
      core.setParameterValueByIndex(idx, v);
      // 关键：写到快照，否则帧末 loadParameters 会复原
      if (core._savedParameters) core._savedParameters[idx] = v;
    } catch (e) {}
  });
  return 'HOOKED idx=' + idx;
})()
"""


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1400, 1000), tag="am")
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
        time.sleep(0.5)

        for v in (-1, 0, 1):
            pg.ev("window.__mcTarget = %s; 'set'" % v)
            time.sleep(1.0)
            st = pg.ev(r"""(() => {
              const c=window.__l2CoreRef(), i=c.getParameterIndex('MoveCamera');
              const p=c.getDrawableVertexPositions(632);
              return JSON.stringify({
                param:+c.getParameterValueByIndex(i).toFixed(3),
                saved:c._savedParameters?+c._savedParameters[i].toFixed(3):null,
                v632:p?[+p[0].toFixed(2),+p[1].toFixed(2)]:null
              });
            })()""")
            raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
            with open(os.path.join(OUT, "am_%s.png" % str(v).replace("-", "m")), "wb") as f:
                f.write(base64.b64decode(raw["data"]))
            print("target=%s => %s" % (v, st))

        # 拼图
        from PIL import Image, ImageDraw
        ims = []
        for f, lbl in (("am_m1.png", "MoveCamera=-1"), ("am_0.png", "MoveCamera=0"), ("am_1.png", "MoveCamera=+1")):
            p = os.path.join(OUT, f)
            if os.path.exists(p):
                im = Image.open(p).convert("RGB")
                w, h = im.size
                k = 520.0/max(w,h)
                im = im.resize((int(w*k),int(h*k)), Image.LANCZOS)
                ims.append((im,lbl))
        if ims:
            cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
            sheet=Image.new("RGB",(len(ims)*(cw+8)+8, ch+30+8),(24,26,32))
            d=ImageDraw.Draw(sheet)
            for n,(im,lbl) in enumerate(ims):
                x=8+n*(cw+8); sheet.paste(im,(x,8)); d.text((x+4,ch+12),lbl,fill=(230,230,235))
            out=os.path.join(OUT,"compare.jpg")
            sheet.save(out,"JPEG",quality=88)
            print("sheet:",out,sheet.size)
    finally:
        pg.close()


if __name__ == "__main__":
    main()