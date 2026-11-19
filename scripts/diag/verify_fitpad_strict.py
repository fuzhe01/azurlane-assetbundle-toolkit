# -*- coding: utf-8 -*-
"""严格验证 FIT_PAD 假设：必须让 pad 真正生效（重建模型），再测。

上一轮 A/B 里 82% 的变化可能来自「切动作导致重建」，不是 pad。
本脚本：
  ① 在 renderLive2D 之前设 __l2FitPad（利用 URL 参数或重开页面）
  ② 记录模型 scale.x 确认 pad 真的生效
  ③ 再测 Param373 0/20 的变化%
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","pad_strict"); os.makedirs(OUT,exist_ok=True)

def run(pad):
    url="http://127.0.0.1:8778/gallery_v2/?ship=ougen_8"
    pg=poc_cdp.open_poc_page(url,win=(1400,1000),tag="p"+str(pad).replace('.',''))
    try:
        # 在页面脚本执行前注入 pad（CDP 先 navigate 后无法插队，改为加载后立即设再强制重建）
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("window.__l2FitPad=%s;'set'"%pad)
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)
        sc=pg.ev("(()=>{try{const m=window.__l2ModelRef?window.__l2ModelRef():null;return m?String(+m.scale.x.toFixed(5)):'?'}catch(e){return '?'}})()")
        shots={}
        for v in (0,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.2)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"p%s_v%d.png"%(str(pad).replace('.',''),v))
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
    print("%-8s %-12s %s"%("pad","scale.x","变化%"))
    for pad in (1.0, 1.06):
        sc,r=run(pad)
        print("%-8s %-12s %.2f%%"%(pad,sc,r))

if __name__=="__main__": main()