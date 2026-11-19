# -*- coding: utf-8 -*-
"""扫整模相机参数 Param147/148/149/162，找页面里能产生「双视角分屏」的参数。

用户判据（关键）：
  真正的分屏 = 左右两块是**不同视角**（左俯视特写 / 右平视角色）
  假分屏     = 同一画面 + 一条黑线（Param373 的效果）

取证链原文：Param147/148/149/162 各驱动 667 件 = 整模级相机参数。
PoC 里它们各驱动 626 件、range [-30,30]。
其中很可能有一个能产生 MoveCamera 那样的「双视角」效果。

方法：对每个参数设 lo/0/hi 三档截图，拼图交人眼判定。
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
OUT = os.path.join(ROOT, ".diag", "ougen8_camera_sweep")
os.makedirs(OUT, exist_ok=True)

PARAMS = ["Param147", "Param148", "Param149", "Param162"]


def main():
    pg = poc_cdp.open_poc_page(BASE + "/?ship=ougen_8", win=(1400,1000), tag="cs")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)

        from PIL import Image, ImageDraw
        ims=[]
        for pn in PARAMS:
            idx = pg.ev("String(window.__l2CoreRef().getParameterIndex(%r))" % pn)
            if idx in ("-1","582","None"):
                print("%s: not found (%s)" % (pn,idx)); continue
            lo = pg.ev("String(window.__l2CoreRef().getParameterMinimumValue(%s))" % idx)
            hi = pg.ev("String(window.__l2CoreRef().getParameterMaximumValue(%s))" % idx)
            print("%s idx=%s range=[%s,%s]" % (pn,idx,lo,hi))
            # 取 lo / hi 两档
            for val,tag in ((float(lo),"lo"),(float(hi),"hi")):
                pg.ev("(()=>{const c=window.__l2CoreRef();c.setParameterValueByIndex(%s,%s);c._savedParameters&&(c._savedParameters[%s]=%s);return 1})()" % (idx,val,idx,val))
                time.sleep(0.5)
                raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
                p=os.path.join(OUT,"%s_%s.png"%(pn,tag))
                with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
                im=Image.open(p).convert("RGB")
                w,h=im.size; k=340.0/max(w,h)
                im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
                ims.append((im,"%s=%s (%s)"%(pn,val,tag)))
                # 恢复
                pg.ev("(()=>{const c=window.__l2CoreRef();c.setParameterValueByIndex(%s,0);c._savedParameters&&(c._savedParameters[%s]=0);return 1})()"%(idx,idx))
                time.sleep(0.3)

        if ims:
            cols=4; rows=(len(ims)+cols-1)//cols
            cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
            sheet=Image.new("RGB",(cols*(cw+8)+8, rows*(ch+26+8)+8),(24,26,32))
            d=ImageDraw.Draw(sheet)
            for n,(im,lbl) in enumerate(ims):
                r,c=divmod(n,cols); x=8+c*(cw+8); y=8+r*(ch+26+8)
                sheet.paste(im,(x,y)); d.text((x+4,y+ch+5),lbl,fill=(230,230,235))
            out=os.path.join(OUT,"sweep.jpg")
            q=90
            while True:
                sheet.save(out,"JPEG",quality=q)
                if os.path.getsize(out)<=200*1024 or q<=45: break
                q-=8
            print("sheet:",out,sheet.size,round(os.path.getsize(out)/1024),"KB")
    finally:
        pg.close()

if __name__=="__main__": main()