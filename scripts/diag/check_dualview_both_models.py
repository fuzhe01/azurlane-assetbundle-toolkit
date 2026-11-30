# -*- coding: utf-8 -*-
"""核实：feiteliekaer_4 idle17 是否真能呈现「两个画面」（双视角）。

GAPS.md:167 记载：「feiteliekaer_4 idle17 下『两个画面并存』（游戏里初始只有左边画面）」
⇒ 说明页面**本来是能出双视角的**，只是当时判定为"初始不该有"。

本脚本：播 idle17，touch_drag28 取 -30/0/+30，截图看是否两个画面。
同时对比 ougen_8 的同一现象。
"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","feiteliekaer_dual"); os.makedirs(OUT,exist_ok=True)

def run(ship, clip, param, vals, tag):
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship="+ship,win=(1400,1000),tag=tag)
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        r=pg.ev("String((typeof window.__l2play==='function')?window.__l2play(%r):'no')"%clip)
        print("%s play %s => %s"%(ship,clip,r))
        time.sleep(2.5)
        from PIL import Image, ImageDraw
        ims=[]
        for v in vals:
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget[%r]=%s;return 1})()"%(param,v))
            time.sleep(0.9)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"%s_%s.png"%(ship,str(v).replace("-","m")))
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=360.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"%s=%s"%(param,v)))
            print("  %s=%s saved"%(param,v))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(len(ims)*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),l,fill=(230,230,235))
        out=os.path.join(OUT,"%s_compare.jpg"%ship); sheet.save(out,"JPEG",quality=86)
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__":
    run("feiteliekaer_4","idle17","touch_drag28",[-30,0,30],"ft")
    print()
    run("ougen_8","idle8","Param373",[0,10,20],"og")