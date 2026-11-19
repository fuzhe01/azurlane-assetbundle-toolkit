# -*- coding: utf-8 -*-
"""实测：当前界限 vMin=4.57 / vMax=15.32 下，两侧画面到底还剩多少？

§176 记录：vMin 处左99.4%/右99.7%，vMax 处左99.7%/右99.1%
（该指标是「可见区域内有多少内容」，不是「左右各占多少画面」）

本脚本额外测：
  · 不夹取（0 / 20）vs 夹取（4.57 / 15.32）的画面差异
  · 每一档的「左半画面 / 右半画面」实际像素占比
  · 角色头部在各档是否还在画面内（用画面内容包围盒左侧起点判断）
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","limit_test"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="lim")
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

        # 读当前界限
        info=pg.ev("(typeof window.__splitInfo==='function')?JSON.stringify(window.__splitInfo()):'no'")
        print("__splitInfo:",info)

        from PIL import Image, ImageDraw
        import numpy as np
        rows=[]
        vals=[0, 4.57, 8, 10, 12, 15.32, 20]
        for v in vals:
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.0)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(v).replace('.','_'))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB")
            a=np.asarray(im)
            # 只在模型区域内统计（去掉 UI 面板：右侧 x>40% 且 y 在 12%~88%）
            h,w,_=a.shape
            crop=a[int(h*0.14):int(h*0.86), int(w*0.16):int(w*0.94)]
            ch,cw,_=crop.shape
            mid=cw//2
            L=crop[:,:mid]; R=crop[:,mid:]
            # “有内容”判据：非纯黑且非纯白（黑=遮掉了，白=背景露底）
            def contentFrac(x):
                g=x.astype(int)
                mx=g.max(axis=2); mn=g.min(axis=2)
                # 暗度 >20 且饱和度/亮度不是极端白
                isblack = mx < 22
                iswhite = (mn > 236) & ((mx-mn) < 12)
                good = (~isblack) & (~iswhite)
                return float(good.mean())
            rows.append((v, contentFrac(L), contentFrac(R), p))
            print("Param373=%-6s 左内容 %.1f%%  右内容 %.1f%%"%(v, rows[-1][1]*100, rows[-1][2]*100))

        # 拼图
        ims=[]
        for v,lf,rf,p in rows:
            im=Image.open(p).convert("RGB"); w,h=im.size; k=320.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"v=%s L%.0f%% R%.0f%%"%(v,lf*100,rf*100)))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        cols=4; rr=(len(ims)+cols-1)//cols
        sheet=Image.new("RGB",(cols*(cw+5)+5, rr*(ch+22+5)+5),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            r,c=divmod(n,cols); x=5+c*(cw+5); y=5+r*(ch+22+5)
            sheet.paste(im,(x,y)); d.text((x+3,y+ch+4),l,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg")
        q=88
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=50: break
            q-=8
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__": main()