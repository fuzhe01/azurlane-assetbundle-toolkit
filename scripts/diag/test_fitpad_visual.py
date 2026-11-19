# -*- coding: utf-8 -*-
"""视觉验证：FIT_PAD=1.06 下，Param373 拖动是什么效果。

若这个就是用户说的"之前做到过的效果"，那修复方式就是
「ougen_8 恢复 FIT_PAD=1.06」。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","pad106_visual"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="pv")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        # 关键：先设 FIT_PAD=1.06，再重新渲染才生效
        pg.ev("window.__l2FitPad=1.06;'set'")
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)

        from PIL import Image, ImageDraw
        ims=[]
        for v in (0,4.5,8,10,12,15.3,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.0)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(v).replace('.','_'))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=330.0/max(w,h)
            ims.append((im.resize((int(w*k),int(h*k)),Image.LANCZOS),"v=%s"%v))
            print("v=%s saved"%v)
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        cols=4; rows=(len(ims)+cols-1)//cols
        sheet=Image.new("RGB",(cols*(cw+5)+5, rows*(ch+22+5)+5),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            r,c=divmod(n,cols); x=5+c*(cw+5); y=5+r*(ch+22+5)
            sheet.paste(im,(x,y)); d.text((x+3,y+ch+4),l,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg")
        q=86
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=6
        print("sheet:",out,sheet.size)
    finally: pg.close()

if __name__=="__main__": main()