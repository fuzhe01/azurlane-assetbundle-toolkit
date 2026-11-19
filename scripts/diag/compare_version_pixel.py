# -*- coding: utf-8 -*-
"""对比 c47cf59（最初实现）与当前版本：Param373 的像素效果。

当年记录：Param373 0→20 时「画面差分包围盒 [888,78..1105,700] → [25,78..1105,700]，
变化像素 8.9% → 65.4%」。若当前版本达不到这个数字，就说明效果退化了。

做法：两个版本各开页面，设 Param373 = lo / hi，各截一张图，算像素差分。
"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

OUT=os.path.join(ROOT,".diag","ver_diff"); os.makedirs(OUT,exist_ok=True)

def measure(url, tag):
    pg=poc_cdp.open_poc_page(url,win=(1400,1000),tag=tag)
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)
        shots={}
        for v in (0,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.2)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"%s_v%d.png"%(tag,v))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            shots[v]=p
        # 读回参数值确认
        vals={}
        for v in (0,20):
            vals[v]=pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');return i<0?'NO':String(+c.getParameterValueByIndex(i).toFixed(2))})()")
        return shots, vals
    finally: pg.close()

def diff(a,b):
    from PIL import Image
    import numpy as np
    A=np.asarray(Image.open(a).convert("RGB")).astype(int)
    B=np.asarray(Image.open(b).convert("RGB")).astype(int)
    if A.shape!=B.shape:
        return {"err":"shape %s vs %s"%(A.shape,B.shape)}
    d=np.abs(A-B).max(axis=2)
    m=d>8
    ratio=m.sum()/m.size
    ys,xs=np.nonzero(m)
    box=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if m.any() else None
    return {"ratio":round(ratio*100,2),"box":box}

def main():
    for url,tag,label in [
        ("http://127.0.0.1:8778/gv_c47cf59/?ship=ougen_8","c47","c47cf59(最初)"),
        ("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8","cur","当前HEAD"),
    ]:
        try:
            shots,vals=measure(url,tag)
            r=diff(shots[0],shots[20])
            print("%-14s 参数读回 %s → 变化像素 %s%%  包围盒 %s"%(
                label, vals, r.get("ratio"), r.get("box")))
        except Exception as e:
            print("%-14s ERR %s"%(label,e))

if __name__=="__main__": main()