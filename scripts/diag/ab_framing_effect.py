# -*- coding: utf-8 -*-
"""A/B：16:9 取景 / FIT_PAD 对 Param373 视觉变化量的影响。

当年（2026-10-30）测量：变化像素 65.4%，包围盒宽 1080
现在：6.76%，宽 693

假设：2026-11-14 的「16:9 虚拟画布 + FIT_PAD」把模型缩小，
      导致线的可见行程缩短 ⇒ 视觉变化量剧减。

做法：分别切换
  ① __l2Canvas16x9=0（关 16:9，恢复铺满）
  ② __l2FitPad=1.06（旧 FIT_PAD）
  ③ 两者都改
测每组的变化像素。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","ab_169"); os.makedirs(OUT,exist_ok=True)

def measure(pg, tag):
    """设 0/20 各截一帧，返回变化像素% 与包围盒"""
    shots={}
    for v in (0,20):
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
        time.sleep(1.2)
        raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
        p=os.path.join(OUT,"%s_v%d.png"%(tag,v))
        open(p,"wb").write(base64.b64decode(raw["data"]))
        shots[v]=p
    from PIL import Image
    import numpy as np
    rect=json.loads(pg.ev("""(()=>{const c=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
      const r=c.getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});})()"""))
    A=np.asarray(Image.open(shots[0]).convert("RGB")).astype(int)
    B=np.asarray(Image.open(shots[20]).convert("RGB")).astype(int)
    x0,y0,w,h=int(rect["x"]),int(rect["y"]),int(rect["w"]),int(rect["h"])
    a=A[y0:y0+h, x0:x0+w]; b=B[y0:y0+h, x0:x0+w]
    d=np.abs(a-b).max(axis=2); m=d>8
    ys,xs=np.nonzero(m)
    box=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if m.any() else None
    return round(m.sum()/m.size*100,2), box

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="ab")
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

        r1,b1=measure(pg,"base"); print("基线（当前 16:9）: %.2f%%  包围盒 %s"%(r1,b1))

        pg.ev("window.__l2Canvas16x9=0;'set'"); time.sleep(2)
        r2,b2=measure(pg,"no169"); print("关 16:9: %.2f%%  包围盒 %s"%(r2,b2))

        pg.ev("window.__l2FitPad=1.06;'set'"); time.sleep(2)
        r3,b3=measure(pg,"pad106"); print("关16:9 + FIT_PAD=1.06: %.2f%%  包围盒 %s"%(r3,b3))

        pg.ev("window.__l2Canvas16x9=1;'set'"); time.sleep(2)
        r4,b4=measure(pg,"pad106_169"); print("16:9 + FIT_PAD=1.06: %.2f%%  包围盒 %s"%(r4,b4))

        print()
        print("当年记录: 65.4%  包围盒 [25,78..1105,700] 宽 1080")
    finally: pg.close()

if __name__=="__main__": main()