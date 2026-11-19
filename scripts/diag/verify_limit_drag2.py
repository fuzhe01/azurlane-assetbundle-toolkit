# -*- coding: utf-8 -*-
"""正确位置的拖动验证：先找到线在哪，再从线的位置按下拖动。

之前失败是因为从画布中心按下，而线在别处（splitScreenX 正常，只是我没按对）。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","limit_drag2"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="ld2")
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

        info=json.loads(pg.ev("JSON.stringify(window.__splitInfo())"))[0]
        w=json.loads(pg.ev("(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()"))
        cy=int(w["y"]+w["h"]*0.5)
        print("vMin=%.2f vMax=%.2f"%(info["vMin"],info["vMax"]))

        def cur():
            return float(pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');return String(+c.getParameterValueByIndex(i).toFixed(2))})()"))

        def lineX():
            r=pg.ev("""(()=>{const res=[];const rr=document.getElementById('l2wrap').getBoundingClientRect();
              for(let x=0;x<rr.width;x+=2){ const h=window.__splitHitAt(rr.left+x,%d); if(h)res.push(rr.left+x); }
              return res.length? String(Math.round((res[0]+res[res.length-1])/2)) : '';})()"""%cy)
            return int(r) if r else None

        def drag(from_x, dx, steps=20):
            pg.cmd("Input.dispatchMouseEvent",{"type":"mousePressed","x":from_x,"y":cy,"button":"left","buttons":1,"clickCount":1})
            time.sleep(0.1)
            for k in range(1,steps+1):
                pg.cmd("Input.dispatchMouseEvent",{"type":"mouseMoved","x":int(from_x+dx*k/steps),"y":cy,"button":"left","buttons":1})
                time.sleep(0.025)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mouseReleased","x":int(from_x+dx),"y":cy,"button":"left","buttons":0,"clickCount":1})
            time.sleep(0.7)

        # 设到中间，找线
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        x0=lineX()
        print("中间: v=%.2f 线在 x=%s"%(cur(), x0))
        if not x0:
            print("找不到线"); return

        # 向右狂拖 → 应该夹在 vMin
        drag(x0, +700)
        v1=cur(); print("右拖700px → v=%.2f (vMin=%.2f) 在界内=%s"%(v1, info["vMin"], abs(v1-info["vMin"])<0.5))
        p1=os.path.join(OUT,"at_min.png")
        open(p1,"wb").write(base64.b64decode(pg.cmd("Page.captureScreenshot",{"format":"png"})["data"]))

        # 回到中间
        pg.ev("(()=>{window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        x0=lineX()
        print("复位: v=%.2f 线在 x=%s"%(cur(), x0))
        # 向左狂拖 → 应该夹在 vMax
        drag(x0, -700)
        v2=cur(); print("左拖700px → v=%.2f (vMax=%.2f) 在界内=%s"%(v2, info["vMax"], abs(v2-info["vMax"])<0.5))
        p2=os.path.join(OUT,"at_max.png")
        open(p2,"wb").write(base64.b64decode(pg.cmd("Page.captureScreenshot",{"format":"png"})["data"]))

        from PIL import Image, ImageDraw
        ims=[]
        for p,l in ((p1,"夹到 vMin=%.2f"%v1),(p2,"夹到 vMax=%.2f"%v2)):
            im=Image.open(p).convert("RGB"); ww,hh=im.size; k=460.0/max(ww,hh)
            ims.append((im.resize((int(ww*k),int(hh*k)),Image.LANCZOS),l))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(2*(cw+6)+6,ch+24+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),l,fill=(230,230,235))
        out=os.path.join(OUT,"limits.jpg")
        q=88
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=50: break
            q-=8
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__": main()