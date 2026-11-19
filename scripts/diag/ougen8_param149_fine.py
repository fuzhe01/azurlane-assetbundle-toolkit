# -*- coding: utf-8 -*-
"""Param149 精细扫描：签名匹配第一名，找它的分屏档位。

前面全 lo/hi 极值截图里 Param149 是"缩小/放大"，
但签名匹配显示它与 PoC MoveCamera 有 132 件位移一致（远超其他）。
真实分屏可能在中间档，或者需要配合另一个参数。

精细扫 -30..+30 每 5 一档截图。
"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","ougen8_param149_fine"); os.makedirs(OUT,exist_ok=True)
BASE="http://127.0.0.1:8778/gallery_v2"
VALS=[-30,-20,-10,0,10,20,30]

def main():
    pg=poc_cdp.open_poc_page(BASE+"/?ship=ougen_8",win=(1400,1000),tag="p149")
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
        # 清掉其他 dragTarget，避免干扰
        pg.ev("(()=>{window.__l2DragTarget=Object.create(null);return 1})()")
        time.sleep(0.4)
        from PIL import Image, ImageDraw
        ims=[]
        for v in VALS:
            pg.ev("(()=>{window.__l2DragTarget['Param149']=%s;return 1})()"%v)
            time.sleep(0.6)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%d.png"%v)
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=330.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"Param149=%d"%v))
            print("v=%d done"%v)
        cols=4; rows=(len(ims)+cols-1)//cols
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(cols*(cw+6)+6,rows*(ch+24+6)+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            r,c=divmod(n,cols); x=6+c*(cw+6); y=6+r*(ch+24+6)
            sheet.paste(im,(x,y)); d.text((x+4,y+ch+4),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"sweep.jpg"); q=90
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=8
        print("sheet:",out,sheet.size)
    finally: pg.close()
if __name__=="__main__": main()