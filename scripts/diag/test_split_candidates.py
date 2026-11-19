# -*- coding: utf-8 -*-
"""实测 Param149 / Param346 / Param347 / Param147 的视觉分屏效果。

扫描给出候选（边界与内容位移不成比例）：
  Param149  边界 27.4 / 内容 5.8   ← 边界与内容同向但不同量
  Param346  边界  0   / 内容 36.7  ← 只动内容
  Param347  边界  0   / 内容 5.8
  Param147  边界 24.9 / 内容 24.9  ← 完全同步（整体平移）

本脚本对每个参数取 min/mid/max 三档截图，看哪个产生「线在动 + 画面跟随」。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","cand_test"); os.makedirs(OUT,exist_ok=True)

CANDS=[("Param149",-30,0,30),("Param346",-20,0,20),("Param347",-10,0,10),
       ("Param147",-30,0,30),("Param373",0,10,20)]

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="cand")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.5)

        from PIL import Image, ImageDraw
        import numpy as np
        allsh=[]
        for name,lo,mid,hi in CANDS:
            ims=[]
            for v in (lo,mid,hi):
                pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['%s']=%s;return 1})()"%(name,v))
                time.sleep(0.9)
                raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
                p=os.path.join(OUT,"%s_%s.png"%(name,str(v).replace('-','m')))
                open(p,"wb").write(base64.b64decode(raw["data"]))
                im=Image.open(p).convert("RGB"); w,h=im.size; k=340.0/max(w,h)
                ims.append(im.resize((int(w*k),int(h*k)),Image.LANCZOS))
            # 拼成一行
            cw=max(i.size[0] for i in ims); ch=max(i.size[1] for i in ims)
            row=Image.new("RGB",(3*(cw+4)+80,ch+20),(24,26,32))
            d=ImageDraw.Draw(row)
            d.text((4,ch//2),name,fill=(230,230,235))
            for n,im in enumerate(ims):
                row.paste(im,(80+n*(cw+4),4))
            allsh.append(row)
        # 纵向拼
        W=max(r.size[0] for r in allsh); H=sum(r.size[1]+4 for r in allsh)+4
        sheet=Image.new("RGB",(W,H),(16,18,22))
        y=4
        for r in allsh:
            sheet.paste(r,(0,y)); y+=r.size[1]+4
        out=os.path.join(OUT,"candidates.jpg")
        q=86
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=6
        print("sheet:",out, sheet.size)
    finally: pg.close()

if __name__=="__main__": main()