# -*- coding: utf-8 -*-
"""验证方案 A：ougen_8 关闭 16:9 取景后的分屏拖动效果（全套截图）。"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","planA_visual"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="pa")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        # 关 16:9（模拟方案 A）
        pg.ev("window.__l2Canvas16x9=0;1")
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)
        sc=pg.ev("(()=>{const m=window.__l2ModelRef();return String(+m.scale.x.toFixed(5))})()")
        info=json.loads(pg.ev("JSON.stringify(window.__splitInfo())"))[0]
        print("scale=",sc," vMin=%.2f vMax=%.2f"%(info["vMin"],info["vMax"]))

        from PIL import Image, ImageDraw
        ims=[]
        vals=[0, info["vMin"], 8, 10, 12, info["vMax"], 20]
        for v in vals:
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.0)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(round(v,2)).replace('.','_'))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=330.0/max(w,h)
            ims.append((im.resize((int(w*k),int(h*k)),Image.LANCZOS),"v=%.2f"%v))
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