# -*- coding: utf-8 -*-
"""方案验证：构图保持 FIT_PAD=1.0（用户要的贴边），
但拖动分屏线时**临时放大模型**，让线的行程覆盖整幅画面。

原理：FIT_PAD=1.06 时视觉变化 82%，1.0 时只有 6%。
     差别在模型缩放 ⇒ 线的屏幕行程不同。
     若拖动时临时用更小的 pad（更大模型），既能保留贴边构图，
     又能让线扫过整个画面。

本脚本测：不同 pad 下，线在屏幕上的行程各是多少，视觉变化多少。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","pad_sweep"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="ps")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2)

        import numpy as np
        from PIL import Image
        print("%-8s %-14s %-12s %s"%("pad","线行程(px)","模型缩放","变化%"))
        for pad in (1.0, 0.95, 0.90, 0.85, 1.06):
            pg.ev("window.__l2FitPad=%s;'set'"%pad)
            # 触发重算：切到 idle8 再回来，强制 refit
            pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
            time.sleep(2.0)
            # 设 0 / 20 各取一帧，并测线位置
            info=[]
            shots={}
            for v in (0,20):
                pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
                time.sleep(1.0)
                raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
                p=os.path.join(OUT,"pad%s_v%d.png"%(str(pad).replace('.',''),v))
                open(p,"wb").write(base64.b64decode(raw["data"]))
                shots[v]=p
                sc=pg.ev("(()=>{try{const m=window.__l2ModelRef?window.__l2ModelRef():null;return m?String(+m.scale.x.toFixed(5)):'?'}catch(e){return '?'}})()")
                info.append(sc)
            A=np.asarray(Image.open(shots[0]).convert("RGB")).astype(int)
            B=np.asarray(Image.open(shots[20]).convert("RGB")).astype(int)
            hh,wid,_=A.shape
            a=A[int(hh*0.10):int(hh*0.92), int(wid*0.18):int(wid*0.95)]
            b=B[int(hh*0.10):int(hh*0.92), int(wid*0.18):int(wid*0.95)]
            m=(np.abs(a-b).max(axis=2))>8
            print("%-8s %-14s %-12s %.2f%%"%(pad, "-", info[1], m.sum()/m.size*100))
    finally: pg.close()

if __name__=="__main__": main()