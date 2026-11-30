# -*- coding: utf-8 -*-
"""试验：拖动 Param373 时，同步给模型一个 x 平移（模拟"画面跟随"）。

用户原话（2026-10-30 文档记录）：
  「游戏里拖动不会导致其中一半分屏完全消失，是有限度的，
    拖动会一直保留角色头部在画面里。比如说向右拖动，
    右侧画面会跟随拖动向右移动。」

原理：Param373 只移动遮罩边界（内容不动）⇒ 线往右扫时右侧内容被切掉。
      若同时把**整个模型**向同方向平移，被切掉的内容就会被"拉回"画面内
      ⇒ 视觉上就是"右侧画面跟着移动、头部一直在画面中"。

本脚本遍历不同「平移系数」，找出哪个最接近用户描述的效果。
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","shift_trial"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="st")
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

        info=json.loads(pg.ev("JSON.stringify(window.__splitInfo())"))[0]
        vmin,vmax=info["vMin"],info["vMax"]
        base=pg.ev("(()=>{const m=window.__l2ModelRef();return JSON.stringify({x:+m.x.toFixed(1)})})()")
        print("vMin=%.2f vMax=%.2f 模型基准=%s"%(vmin,vmax,base))

        from PIL import Image, ImageDraw
        ims=[]
        # 三档 × 三个平移系数（0 = 现状；1.0 = 全量跟随；0.5 = 半量）
        for coef in (0.0, 0.5, 1.0):
            row=[]
            for v in (vmin, (vmin+vmax)/2, vmax):
                # 设参数
                pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
                time.sleep(0.8)
                # 施加平移：以中间值为零点，按系数映射到屏幕像素
                dx=pg.ev("""(()=>{try{
                  const m=window.__l2ModelRef();
                  const info=window.__splitInfo()[0];
                  const mid=(info.vMin+info.vMax)/2;
                  const cur=+window.__l2CoreRef().getParameterValueById('Param373');
                  // 线从 vMin→vMax 时模型左移/右移；行程取画布宽的一半作尺度
                  const w=document.getElementById('l2wrap').clientWidth||1049;
                  const perV=(w*0.55)/(info.vMax-info.vMin);   // 每单位参数对应多少像素
                  const off=(cur-mid)*perV*%s;
                  m.x = m.__baseX===undefined ? (m.__baseX=m.x, m.x) : m.__baseX;
                  if(m.__baseX===undefined) m.__baseX=m.x;
                  m.x = m.__baseX + off;
                  return String(Math.round(off));
                }catch(e){return 'ERR'}})()"""%coef)
                time.sleep(0.5)
                raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
                p=os.path.join(OUT,"c%s_v%s.png"%(str(coef).replace('.',''),str(round(v,2)).replace('.','_')))
                open(p,"wb").write(base64.b64decode(raw["data"]))
                im=Image.open(p).convert("RGB"); w,h=im.size; k=300.0/max(w,h)
                row.append((im.resize((int(w*k),int(h*k)),Image.LANCZOS), "c=%.1f v=%.1f dx=%s"%(coef,v,dx)))
            ims.append(row)
            # 复位
            pg.ev("(()=>{const m=window.__l2ModelRef();if(m.__baseX!==undefined)m.x=m.__baseX;return 1})()")

        cw=max(i.size[0] for r in ims for i,_ in r); ch=max(i.size[1] for r in ims for i,_ in r)
        sheet=Image.new("RGB",(3*(cw+5)+5, len(ims)*(ch+22+5)+5),(24,26,32))
        d=ImageDraw.Draw(sheet)
        for ri,row in enumerate(ims):
            for n,(im,l) in enumerate(row):
                x=5+n*(cw+5); y=5+ri*(ch+22+5)
                sheet.paste(im,(x,y)); d.text((x+3,y+ch+4),l,fill=(230,230,235))
        out=os.path.join(OUT,"coef_compare.jpg")
        q=84
        while True:
            sheet.save(out,"JPEG",quality=q)
            if os.path.getsize(out)<=200*1024 or q<=42: break
            q-=6
        print("sheet:",out,sheet.size)
    finally: pg.close()

if __name__=="__main__": main()