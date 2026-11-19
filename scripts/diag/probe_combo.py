# -*- coding: utf-8 -*-
"""组合实验：MoveCamera + Param373 同时设置，看能否触发双视角。

之前都单独测。可能这两个参数必须**同时**动（真源两行：TouchDrag20→MoveCamera
和另一行负责遮罩），页面只驱动其中一个所以无效。
"""
import base64, os, sys, time, json
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","combo_test"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="cb")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2)

        from PIL import Image, ImageDraw
        ims=[]
        combos=[('MoveCamera',-1,'Param373',0),('MoveCamera',-1,'Param373',20),
                ('MoveCamera',0,'Param373',10),('MoveCamera',1,'Param373',0),
                ('MoveCamera',1,'Param373',20)]
        for mv,p373 in [(-1,0),(-1,20),(0,10),(1,0),(1,20)]:
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
                  "window.__l2DragTarget['MoveCamera']=%s;window.__l2DragTarget['Param373']=%s;return 1})()"%(mv,p373))
            time.sleep(0.9)
            st=pg.ev("""(()=>{const c=window.__l2CoreRef();const p=c._model.parameters;const v=c._model.drawables.vertexPositions[632];
              let i=-1;for(let k=0;k<p.count;k++)if(p.ids[k]==='MoveCamera'){i=k;break;}
              return 'MC='+(+p.values[i].toFixed(2))+' v632x='+(+v[0].toFixed(2));})()""")
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            f=os.path.join(OUT,"mc%s_p%s.png"%(str(mv).replace('-','m'),p373))
            with open(f,"wb") as fh: fh.write(base64.b64decode(raw["data"]))
            im=Image.open(f).convert("RGB"); w,h=im.size; k=340.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"MC=%s P373=%s"%(mv,p373)))
            print("MC=%s P373=%s => %s"%(mv,p373,st))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(len(ims)*(cw+6)+6,ch+26+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),l,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=86)
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__": main()