# -*- coding: utf-8 -*-
"""端到端验收：ougen_8 全幅取景 + 分屏拖动 + 界限 + 其它模型零回退。"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","e2e_planA"); os.makedirs(OUT,exist_ok=True)

def main():
    ok=True
    # ① ougen_8：全幅 + 拖动 + 界限
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="e1")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)

        sc=pg.ev("(()=>{const m=window.__l2ModelRef();return String(+m.scale.x.toFixed(5))})()")
        sr=pg.ev("JSON.stringify(window.__l2SubRect())")
        print("① ougen_8 scale=%s  subRect=%s"%(sc,sr))
        if abs(float(sc)-0.21286)>0.005:
            print("   ✗ scale 不是全幅值（期望 0.21286）"); ok=False
        else:
            print("   ✓ 全幅取景生效")

        info=json.loads(pg.ev("JSON.stringify(window.__splitInfo())"))[0]
        w=json.loads(pg.ev("(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()"))
        cy=int(w["y"]+w["h"]*0.5)
        def cur():
            return float(pg.ev("(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');return String(+c.getParameterValueByIndex(i).toFixed(2))})()"))
        def lineX():
            r=pg.ev("""(()=>{const res=[];const rr=document.getElementById('l2wrap').getBoundingClientRect();
              for(let x=0;x<rr.width;x+=2){const h=window.__splitHitAt(rr.left+x,%d);if(h)res.push(rr.left+x);}
              return res.length?String(Math.round((res[0]+res[res.length-1])/2)):'';})()"""%cy)
            return int(r) if r else None
        def drag(fx,dx,steps=20):
            pg.cmd("Input.dispatchMouseEvent",{"type":"mousePressed","x":fx,"y":cy,"button":"left","buttons":1,"clickCount":1})
            time.sleep(0.1)
            for k in range(1,steps+1):
                pg.cmd("Input.dispatchMouseEvent",{"type":"mouseMoved","x":int(fx+dx*k/steps),"y":cy,"button":"left","buttons":1})
                time.sleep(0.025)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mouseReleased","x":int(fx+dx),"y":cy,"button":"left","buttons":0,"clickCount":1})
            time.sleep(0.7)

        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        time.sleep(1.0)
        x0=lineX(); print("② 中间 v=%.2f 线在 x=%s (vMin=%.2f vMax=%.2f)"%(cur(),x0,info["vMin"],info["vMax"]))
        if x0:
            drag(x0,+700); v1=cur()
            print("   右拖700 → v=%.2f 夹在 vMin=%s"%(v1, abs(v1-info["vMin"])<0.5))
            if abs(v1-info["vMin"])>=0.5: ok=False
            pg.ev("(()=>{window.__l2DragTarget['Param373']=10;return 1})()"); time.sleep(1.0)
            x0=lineX()
            if x0:
                drag(x0,-900); v2=cur()
                print("   左拖900 → v=%.2f 夹在 vMax=%s"%(v2, abs(v2-info["vMax"])<0.5))
                if abs(v2-info["vMax"])>=0.5: ok=False
        # 三档截图
        from PIL import Image, ImageDraw
        ims=[]
        for v in (info["vMin"],10,info["vMax"]):
            pg.ev("(()=>{window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(1.0)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,"v%s.png"%str(round(v,2)).replace('.','_'))
            open(p,"wb").write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); ww,hh=im.size; k=400.0/max(ww,hh)
            ims.append((im.resize((int(ww*k),int(hh*k)),Image.LANCZOS),"v=%.2f"%v))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+6)+6,ch+24+6),(24,26,32)); d=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=6+n*(cw+6); sheet.paste(im,(x,6)); d.text((x+4,ch+10),l,fill=(230,230,235))
        out=os.path.join(OUT,"ougen8.jpg")
        q=86
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=45: break
            q-=6
        print("③ sheet:",out)
    finally: pg.close()

    # ② 其它模型零回退（应仍是 16:9）
    for ship in ("feiteliekaer_4","aerbien_3"):
        pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship="+ship,win=(1200,900),tag="e2"+ship[:3])
        try:
            for i in range(60):
                time.sleep(1)
                if pg.ev("String(typeof window.__l2Rows)")=="function": break
            pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
            for i in range(50):
                time.sleep(1)
                if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
            time.sleep(1)
            sr=pg.ev("(()=>{try{return JSON.stringify(window.__l2SubRect())}catch(e){return '?'}})()")
            ar=json.loads(sr).get("ar") if sr and sr!="?" else None
            print("④ %s subRect.ar=%s （应为 True=仍16:9）"%(ship,ar))
            if ar is not True: ok=False
        finally: pg.close()

    print()
    print("总判定:", "PASS" if ok else "FAIL")

if __name__=="__main__": main()