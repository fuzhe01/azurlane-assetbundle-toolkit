# -*- coding: utf-8 -*-
"""验证：真实拖动时，界限是否生效（拖到画布外会不会被夹住）。

用户原话：「拖动必须有界限，不能让一半完全消失」
判据：
  ① 向左狂拖 → 参数值夹在 vMax 附近（不越界）
  ② 向右狂拖 → 参数值夹在 vMin 附近
  ③ 两端截图：两侧都有内容（不出现整块黑/白）
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","limit_drag"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="ld")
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
        print("vMin=%.2f vMax=%.2f cur=%.2f"%(info["vMin"],info["vMax"],info["cur"]))

        wrap=json.loads(pg.ev("""(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();
          return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()"""))
        cy=int(wrap["y"]+wrap["h"]*0.5)

        def cur():
            return float(pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');return String(+c.getParameterValueByIndex(i).toFixed(2))})()"))

        def shot(name):
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,name)
            open(p,"wb").write(base64.b64decode(raw["data"]))
            return p

        # 先把线拖到中间（用目标表，便于定位起始点）
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        midv=cur(); print("起始(设10) 实际=%.2f"%midv)
        # 找线在屏幕的位置
        sx=pg.ev("""(()=>{try{const r=window.__splitInfo?null:null;return 'na'}catch(e){return 'na'}})()""")

        # 模拟真实拖动：从画布中部按下，狂拖到极左/极右
        cx=int(wrap["x"]+wrap["w"]*0.5)
        # 先按下再拖（真拖动路径）
        for label,dx in (("drag_far_left",+900),("drag_far_right",-900)):
            pg.cmd("Input.dispatchMouseEvent",{"type":"mousePressed","x":cx,"y":cy,"button":"left","buttons":1,"clickCount":1})
            time.sleep(0.15)
            steps=18
            for k in range(1,steps+1):
                pg.cmd("Input.dispatchMouseEvent",{"type":"mouseMoved","x":cx+int(dx*k/steps),"y":cy,"button":"left","buttons":1})
                time.sleep(0.03)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mouseReleased","x":cx+dx,"y":cy,"button":"left","buttons":0,"clickCount":1})
            time.sleep(0.6)
            v=cur()
            p=shot(label+".png")
            inrange = (info["vMin"]-0.05) <= v <= (info["vMax"]+0.05)
            print("%-16s 拖 %+dpx → 参数=%.2f  在界限内=%s"%(label,dx,v,inrange))
            # 复位到中间
            pg.ev("(()=>{window.__l2DragTarget['Param373']=10;return 1})()")
            time.sleep(0.6)

        # 两端补拍（直接用值，确认两侧都有内容）
        from PIL import Image, ImageDraw
        import numpy as np
        ims=[]
        for tag,v in (("min",info["vMin"]),("max",info["vMax"])):
            pg.ev("(()=>{window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.0)
            p=shot("limit_%s.png"%tag)
            a=np.asarray(Image.open(p).convert("RGB"))
            h,w,_=a.shape
            crop=a[int(h*0.14):int(h*0.86), int(w*0.16):int(w*0.94)]
            mx=crop.max(axis=2)
            black=float((mx<22).mean())
            print("界限 %s v=%.2f → 黑占比 %.1f%%"%(tag,v,black*100))
            im=Image.open(p).convert("RGB"); ww,hh=im.size; k=460.0/max(ww,hh)
            ims.append((im.resize((int(ww*k),int(hh*k)),Image.LANCZOS),"界限%s v=%.2f"%(tag,v)))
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