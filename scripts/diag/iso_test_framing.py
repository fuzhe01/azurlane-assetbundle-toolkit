# -*- coding: utf-8 -*-
"""严格验证：__l2Canvas16x9=0（关闭 16:9 取景，模型铺满视口）
是否就是让 Param373 视觉变化回到 65%~82% 的那个开关。

上一轮 A/B 结果（同一页面内）：
  基线（16:9 开）    6.30%
  关 16:9            7.55%   ← 单关这个没大变化
  关16:9 + pad1.06  82.36%   ← 两个一起才大
  16:9 + pad1.06    79.28%

奇怪的是后两个都大 ⇒ 说明是**累积效应**（多次 play idle8 累积）或
FIT_PAD 在重新 refit 时才被读。

本脚本：每组用**全新页面**，只改一个变量，避免累积污染。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","iso_test"); os.makedirs(OUT,exist_ok=True)

def run(tag, setup_js=None):
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag=tag)
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        if setup_js: pg.ev(setup_js)
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)
        sc=pg.ev("(()=>{try{const m=window.__l2ModelRef();return String(+m.scale.x.toFixed(5))}catch(e){return '?'}})()")
        shots={}
        for v in (0,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.2)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"%s_v%d.png"%(tag,v))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            shots[v]=p
        import numpy as np
        from PIL import Image
        A=np.asarray(Image.open(shots[0]).convert("RGB")).astype(int)
        B=np.asarray(Image.open(shots[20]).convert("RGB")).astype(int)
        hh,wid,_=A.shape
        a=A[int(hh*0.10):int(hh*0.92), int(wid*0.18):int(wid*0.95)]
        b=B[int(hh*0.10):int(hh*0.92), int(wid*0.18):int(wid*0.95)]
        m=(np.abs(a-b).max(axis=2))>8
        return sc, round(m.sum()/m.size*100,2)
    finally:
        pg.close()

def main():
    cases=[
        ("A 默认", None),
        ("B 关16:9", "window.__l2Canvas16x9=0;1"),
        ("C pad1.06", "window.__l2FitPad=1.06;1"),
        ("D 关16:9+pad1.06", "window.__l2Canvas16x9=0;window.__l2FitPad=1.06;1"),
    ]
    print("%-20s %-10s %s"%("case","scale.x","变化%"))
    for name,js in cases:
        sc,r=run(name.split()[0].lower(), js)
        print("%-20s %-10s %.2f%%"%(name,sc,r))

if __name__=="__main__": main()