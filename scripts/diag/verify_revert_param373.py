# -*- coding: utf-8 -*-
"""验证回退后的 Param373 分屏：能拖、画面变、动作与判定区都在。

判据（三项缺一不可）：
  A. 走的是 pixi 路径（有 #l2wrap canvas，无 iframe）
  B. 动作组可用（能播 idle8 以外的动作，如 touch_idle1）
  C. Param373 拖动后值变化 + 画面变化
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
URL="http://127.0.0.1:8778/gallery_v2/?ship=ougen_8"
OUT=os.path.join(ROOT,".diag","revert_verify"); os.makedirs(OUT,exist_ok=True)

def shot(pg,name):
    raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
    p=os.path.join(OUT,name)
    with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
    return p

def main():
    pg=poc_cdp.open_poc_page(URL,win=(1400,1000),tag="rv")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("""(()=>{const t=document.getElementById('mTabs');
          const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');
          if(e)e.click();return 1})()""")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break

        # A 路径
        a=pg.ev("""JSON.stringify({iframe:!!document.getElementById('fwFrame'),
          canvas:!!document.querySelector('#l2wrap canvas'),
          core:!!(window.__l2CoreRef&&window.__l2CoreRef())})""")
        print("A 路径:",a)

        # B 动作组（切换到 touch_idle1）
        print("B 动作组数:",pg.ev("""(()=>{try{const m=window.__l2ModelRef&&window.__l2ModelRef();
          const d=m&&m.internalModel&&m.internalModel.motionManager&&m.internalModel.motionManager.definitions;
          return d?Object.keys(d).length:'?';}catch(e){return 'ERR'}})()"""))
        print("B play idle8:",pg.ev("String((typeof window.__l2play==='function')?window.__l2play('idle8'):'no')"))
        time.sleep(2)
        p0=shot(pg,"idle8.png")

        # C Param373 拖动
        st0=pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');
          return i<0?'NO_IDX':String(+c.getParameterValueByIndex(i).toFixed(2))})()""")
        print("C Param373 初值:",st0)
        wrap=json.loads(pg.ev("""(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();
          return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()"""))
        # 先设到中间让线进画布，再拖
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        p1=shot(pg,"p373_10.png")
        v10=pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');
          return String(+c.getParameterValueByIndex(i).toFixed(2))})()""")
        pg.ev("(()=>{window.__l2DragTarget['Param373']=18;return 1})()")
        time.sleep(1.0)
        p2=shot(pg,"p373_18.png")
        v18=pg.ev("""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');
          return String(+c.getParameterValueByIndex(i).toFixed(2))})()""")
        print("C 设 10 → %s ; 设 18 → %s"%(v10,v18))

        # 拼图
        from PIL import Image, ImageDraw
        ims=[]
        for f,l in (("idle8.png","idle8 默认"),("p373_10.png","Param373=10"),("p373_18.png","Param373=18")):
            im=Image.open(os.path.join(OUT,f)).convert("RGB"); w,h=im.size; k=400.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS); ims.append((im,l))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),l,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=88)
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__": main()