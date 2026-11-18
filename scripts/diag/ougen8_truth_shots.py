# -*- coding: utf-8 -*-
"""确认 ougen_8 分屏"问题"的真相：不是拖不动，是 idle8 默认看不到线。

数据：
  idle8 默认 Param373=0 → sx≈1435（画布右边界 1341 外）⇒ 线不可见
  Param373=10 → sx≈737（画布内）⇒ 线可见、可拖（已验证连续响应）

问题分类：
  A. 若游戏里 idle8 默认就没有线（要靠玩家先拖）⇒ 完全正常，无需改
  B. 若游戏里 idle8 默认能看到线 ⇒ 我们的 Param373 默认值/构图有偏差

本脚本截两档图供判断。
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

BASE = "http://127.0.0.1:8778/gallery_v2"
OUT = os.path.join(ROOT, ".diag", "ougen8_truth")
os.makedirs(OUT, exist_ok=True)


def main():
    url = BASE + "/?ship=ougen_8"
    pg = poc_cdp.open_poc_page(url, win=(1400, 1000), tag="oth")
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

        # idle8 默认态
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.5)
        v0 = pg.ev("""(() => { const c=window.__l2CoreRef();
          const i=c.getParameterIndex('Param373');
          return c.getParameterValueByIndex(i); })()""")
        raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
        with open(os.path.join(OUT, "idle8_default.png"), "wb") as f:
            f.write(base64.b64decode(raw["data"]))
        print("idle8 默认 Param373 =", v0)

        # 中间档
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.2)
        v10 = pg.ev("""(() => { const c=window.__l2CoreRef();
          const i=c.getParameterIndex('Param373');
          return c.getParameterValueByIndex(i); })()""")
        raw = pg.cmd("Page.captureScreenshot", {"format": "png"})
        with open(os.path.join(OUT, "idle8_param10.png"), "wb") as f:
            f.write(base64.b64decode(raw["data"]))
        print("手动设 10 后 Param373 =", v10)

        # 拼图
        from PIL import Image, ImageDraw
        ims = []
        for f, lbl in (("idle8_default.png", "idle8 默认 (Param373=%s)" % v0),
                       ("idle8_param10.png", "Param373=10（线进画布）")):
            im = Image.open(os.path.join(OUT, f)).convert("RGB")
            w, h = im.size
            k = 560.0/max(w,h)
            im = im.resize((int(w*k),int(h*k)), Image.LANCZOS)
            ims.append((im,lbl))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(2*(cw+8)+8, ch+30+8),(24,26,32))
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