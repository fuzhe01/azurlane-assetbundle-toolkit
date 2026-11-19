# -*- coding: utf-8 -*-
"""验证改配置后：Param162 三档画面 = 用户要的双视角分屏 + 能真实拖动。"""
import base64, json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT,"scripts","diag"))
sys.path.insert(0, os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT = os.path.join(ROOT,".diag","ougen8_param162_final")
os.makedirs(OUT, exist_ok=True)
BASE="http://127.0.0.1:8778/gallery_v2"

def st(pg):
    return pg.ev(r"""(()=>{const c=window.__l2CoreRef(),i=c.getParameterIndex('Param162');
      return JSON.stringify({v:+c.getParameterValueByIndex(i).toFixed(3),
                             tgt:window.__l2DragTarget&&window.__l2DragTarget['Param162']});})()""")

def main():
    pg=poc_cdp.open_poc_page(BASE+"/?ship=ougen_8",win=(1400,1000),tag="p162f")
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
        for v in (-30,-15,0,15,30):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param162']=%s;return 1})()"%v)
            time.sleep(0.8)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"p%d.png"%v)
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=380.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"Param162=%d"%v))
            print("v=%d state=%s"%(v,st(pg)))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(5*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"sweep.jpg"); q=90
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=8
        print("sheet:",out,sheet.size)
    finally: pg.close()
if __name__=="__main__": main()