# -*- coding: utf-8 -*-
"""在部署版 viewer 里手动重放 PoC 成功序列，定位差异。"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
URL="http://127.0.0.1:8778/gallery_v2/vendor/cubismfw/viewer.html?model=ougen_8"
OUT=os.path.join(ROOT,".diag","viewer_manual"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page(URL,win=(1200,900),tag="vm")
    try:
        time.sleep(3)
        # 完全手动重放（不靠 boot）
        print("goto:",pg.ev("String(window.__pocGoto('ougen_8'))"))
        for i in range(30):
            time.sleep(0.5)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "loaded" in d: break
        print("loaded diag:",pg.ev("JSON.stringify(window.__pocDiag())")[:200])
        print("play:",pg.ev("String(window.__pocPlay('idle8'))"))
        time.sleep(1.5)
        print("freeze:",pg.ev("String(window.__pocFreeze(true))"))
        print("set frozen:",pg.ev("window.__L2D_FROZEN=true;'ok'"))
        time.sleep(0.3)
        from PIL import Image, ImageDraw
        ims=[]
        for v in (-1,0,1):
            print("step %s:"%v,pg.ev("String(window.__pocStepDraw('MoveCamera',%s))"%v))
            time.sleep(0.6)
            st=pg.ev("(()=>{const c=window.__pocCore();const p=c.getDrawableVertexPositions(632);return [+p[0].toFixed(2),+p[1].toFixed(2)].join(',')})()")
            print("  v632:",st)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(v).replace("-","m"))
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=380.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"MoveCamera=%d"%v))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=88)
        print("sheet:",out)
    finally: pg.close()
if __name__=="__main__": main()