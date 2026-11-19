# -*- coding: utf-8 -*-
"""复现 2026-10-30 §174 的原始测量：Param373 0→20 的画面差分。

当年记录：
  画面差分包围盒 [888,78..1105,700] → [25,78..1105,700]
  变化像素 8.9% → 65.4%
  （注：8.9% 是「与默认帧的差」，65.4% 是「0 与 20 两帧的差」）

本脚本用 **canvas 元素裁剪**（当年做法）在**当前版本**上复测，
看是否还能得到 65.4% 这个量级。若达不到，说明效果退化了。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","repro_174"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="r174")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)

        # 拿 canvas 的裁剪矩形（当年做法）
        rect=json.loads(pg.ev("""(()=>{const c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
          const r=c.getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});})()"""))
        print("canvas rect:",rect)

        shots={}
        for v in (0,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.2)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%d.png"%v)
            open(p,"wb").write(base64.b64decode(raw["data"]))
            shots[v]=p
            val=pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');return String(+c.getParameterValueByIndex(i).toFixed(2))})()")
            print("v=%d 读回=%s"%(v,val))

        from PIL import Image
        import numpy as np
        A=np.asarray(Image.open(shots[0]).convert("RGB")).astype(int)
        B=np.asarray(Image.open(shots[20]).convert("RGB")).astype(int)
        # 裁到 canvas 区域
        x0,y0=int(rect["x"]),int(rect["y"])
        w,h=int(rect["w"]),int(rect["h"])
        a=A[y0:y0+h, x0:x0+w]; b=B[y0:y0+h, x0:x0+w]
        d=np.abs(a-b).max(axis=2)
        m=d>8
        ratio=m.sum()/m.size*100
        ys,xs=np.nonzero(m)
        box=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if m.any() else None
        print()
        print("=== 当前版本复测（canvas 区域 %dx%d）==="%(w,h))
        print("变化像素: %.2f%%"%(ratio))
        print("变化包围盒: %s  （当年记录 [25,78..1105,700]，宽度 1080）"%(box,))
        if box: print("包围盒宽: %d"%(box[2]-box[0]))
    finally: pg.close()

if __name__=="__main__": main()