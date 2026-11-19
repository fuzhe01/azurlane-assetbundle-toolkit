# -*- coding: utf-8 -*-
"""验证独立查看器 viewer.html 能否加载 ougen_8 并产生双视角分屏。"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
URL="http://127.0.0.1:8778/gallery_v2/vendor/cubismfw/viewer.html?model=ougen_8&clip=idle8"
OUT=os.path.join(ROOT,".diag","viewer_standalone"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page(URL,win=(1200,900),tag="vw")
    try:
        # 等 ready
        ok=False
        for i in range(120):
            time.sleep(0.5)
            r=pg.ev("typeof window.__L2D_READY==='undefined'?'wait':String(window.__L2D_READY)")
            if r=="true": ok=True; print("ready t=%.1fs"%((i+1)*0.5)); break
            if r=="false": print("FAILED ready"); break
        if not ok:
            print("diag:",pg.ev("typeof window.__pocDiag==='function'?JSON.stringify(window.__pocDiag()):'no diag'"))
            print("errors:",pg.ev("JSON.stringify(window.__pocErrors||[])"))
            print("404:",pg.ev("JSON.stringify(window.__poc404||[])"))
            return
        time.sleep(1.0)
        # 三档分屏
        from PIL import Image, ImageDraw
        ims=[]
        for v in (-1,0,1):
            r=pg.ev("String(window.__L2D_SET_SPLIT(%s))"%v)
            time.sleep(0.4)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(v).replace("-","m"))
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=380.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"MoveCamera=%d"%v))
            print("v=%s set=%s"%(v,r))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=88)
        print("sheet:",out)
    finally: pg.close()
if __name__=="__main__": main()