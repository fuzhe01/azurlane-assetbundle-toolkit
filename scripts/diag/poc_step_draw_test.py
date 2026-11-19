# -*- coding: utf-8 -*-
"""freeze + stepDraw：验证稳定的真分屏。

流程：
  1. 加载 ougen_8，播 idle8
  2. freeze(true) 停掉自动 update
  3. stepDraw('MoveCamera', -1/0/+1)：设值 + core.update + 触发重绘
  4. 截图 — 应该是稳定的双视角分屏
"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","cubism_fw","step_draw"); os.makedirs(OUT,exist_ok=True)
BASE="http://127.0.0.1:5199/"

def main():
    pg=poc_cdp.open_poc_page(BASE,win=(1200,900),tag="sd")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d and "ougen_8" in d: break
        pg.ev("String(window.__pocPlay('idle8'))")
        time.sleep(1.5)
        print("freeze:",pg.ev("String(window.__pocFreeze(true))"))
        time.sleep(0.3)
        from PIL import Image, ImageDraw
        ims=[]
        for v in (-1,0,1):
            r=pg.ev("String(window.__pocStepDraw('MoveCamera',%s))"%v)
            time.sleep(0.5)
            st=pg.ev(r"""(()=>{const cm=window.__pocCore();const p=cm.getDrawableVertexPositions(632);
              return JSON.stringify({v632:[+p[0].toFixed(2),+p[1].toFixed(2)]});})()""")
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(v).replace("-","m"))
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=380.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"MoveCamera=%d"%v))
            print("v=%s step=%s %s"%(v,r,st))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=88)
        print("sheet:",out,sheet.size)
    finally: pg.close()
if __name__=="__main__": main()