# -*- coding: utf-8 -*-
"""确认：Param373 全值域扫描，有没有哪一档产生用户要的「斜线分屏」。

页面真实运行时，Param373 从 0 到 20 逐档截图，用像素分析判：
  - 是否出现「一条斜线把画面切成两种不同视角」→ 用户要的效果
  - 还是只有「遮住角色露背景」→ 当前错的效果

判据：两档之间差异的**空间分布**。
  Param373 实测 0→20 差异从右侧 8.9% 扩到 65.4%（取证链数据）
  若只是遮罩开合，差异区是「从右往左逐渐吞掉角色」；
  若真分屏，差异区应该是「整幅画面按一条线重组」。

本脚本逐档截图，交人眼最终判定（附差异指标）。
"""
import base64
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"
OUT = os.path.join(ROOT, ".diag", "ougen8_param_sweep")
os.makedirs(OUT, exist_ok=True)


def main():
    pg = poc_cdp.open_poc_page(BASE + "/?ship=ougen_8", win=(1400,1000), tag="psw")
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

        from PIL import Image, ImageDraw, ImageChops
        ims=[]
        for v in (0,4,8,12,16,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()" % v)
            time.sleep(0.7)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"p%d.png"%v)
            with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB")
            w,h=im.size
            k=400.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"Param373=%d"%v))
            pv=pg.ev("(()=>{const c=window.__l2CoreRef(),i=c.getParameterIndex('Param373');return c.getParameterValueByIndex(i).toFixed(2)})()")
            print("v=%d readback=%s"%(v,pv))

        # 拼 2x3
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+8)+8,2*(ch+28+8)+8),(24,26,32))
        d=ImageDraw.Draw(sheet)
        for n,(im,lbl) in enumerate(ims):
            r,c=divmod(n,3)
            x=8+c*(cw+8); y=8+r*(ch+28+8)
            sheet.paste(im,(x,y)); d.text((x+4,y+ch+5),lbl,fill=(230,230,235))
        out=os.path.join(OUT,"sweep.jpg")
        q=90
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=8
        print("sheet:",out,sheet.size,round(os.path.getsize(out)/1024),"KB")
    finally:
        pg.close()

if __name__=="__main__": main()