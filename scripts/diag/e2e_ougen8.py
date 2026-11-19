# -*- coding: utf-8 -*-
"""端到端：gallery 里 ougen_8 → Live2D 标签 → iframe 官方渲染 → 拖动分屏。"""
import base64, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
URL="http://127.0.0.1:8778/gallery_v2/?ship=ougen_8"
OUT=os.path.join(ROOT,".diag","e2e_ougen8"); os.makedirs(OUT,exist_ok=True)

def shot(pg,name):
    raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
    p=os.path.join(OUT,name)
    with open(p,"wb") as f: f.write(base64.b64decode(raw["data"]))
    return p

def main():
    pg=poc_cdp.open_poc_page(URL,win=(1400,1000),tag="e2e")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function":
                print("page ready"); break
        # 切 live2d tab
        print("tab:",pg.ev(r"""(()=>{const t=document.getElementById('mTabs');
          const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');
          if(!e)return 'no tab'; e.click(); return e.className;})()"""))
        time.sleep(3)
        # 确认 iframe
        print("iframe:",pg.ev("(()=>{const f=document.getElementById('fwFrame');return f?f.src:'NO_FRAME'})()"))
        time.sleep(3)
        p1=shot(pg,"initial.png")
        # 检查 iframe 内部 ready
        print("frame diag:",pg.ev("""(()=>{try{const f=document.getElementById('fwFrame');
          return f.contentWindow.__L2D_STATE ? f.contentWindow.__L2D_STATE() : 'no api';}catch(e){return String(e)}})()""")[:160])
        # 真实拖动
        stage=pg.ev("""(()=>{const s=document.getElementById('fwStage');if(!s)return null;
          const r=s.getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});})()""")
        import json
        if stage:
            s=json.loads(stage); y=int(s['y']+s['h']/2); x0=int(s['x']+s['w']/2)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mousePressed","x":x0,"y":y,"button":"left","buttons":1,"clickCount":1})
            for dx in (-80,-160,-240):
                pg.cmd("Input.dispatchMouseEvent",{"type":"mouseMoved","x":x0+dx,"y":y,"button":"left","buttons":1})
                time.sleep(0.25)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mouseReleased","x":x0-240,"y":y,"button":"left","buttons":0,"clickCount":1})
            time.sleep(0.5)
            print("pct:",pg.ev("(()=>{const e=document.getElementById('fwPct');return e?e.textContent:'?'})()"))
            p2=shot(pg,"dragged.png")
            print("shots:",p1,p2)
        # 拼图
        from PIL import Image, ImageDraw
        ims=[]
        for f,l in (("initial.png","拖动前"),("dragged.png","拖动后")):
            im=Image.open(os.path.join(OUT,f)).convert("RGB"); w,h=im.size; k=520.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS); ims.append((im,l))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(2*(cw+8)+8,ch+28+8),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=8+n*(cw+8); sheet.paste(im,(x,8)); d.text((x+4,ch+12),l,fill=(230,230,235))
        out=os.path.join(OUT,"compare.jpg"); sheet.save(out,"JPEG",quality=88)
        print("sheet:",out)
    finally: pg.close()

if __name__=="__main__": main()