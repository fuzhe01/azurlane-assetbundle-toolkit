# -*- coding: utf-8 -*-
"""二分法：把近期各版本的 index.html 部署到临时目录，逐个截图对比分屏效果。

方法：在 Output 下建临时版本目录，复制/链接 vendor 与数据，写该版本 index.html，
用同一 URL 访问，Param373 设 0/10/20 三档截图。

用法：py -3 scripts/diag/bisect_split.py [--list]
"""
import base64, json, os, shutil, subprocess, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

# 近期改过 index.html 的提交（新→旧）
VERSIONS=[
    ("HEAD","当前"),
    ("ba4ca7a","11-18 恢复分屏线"),
    ("e64dc2c","11-18 标尺出口"),
    ("73cc6bd","11-17 G-31"),
    ("da72d8d","11-17 G-28"),
    ("a28c4ac","11-14 贴边构图"),
]
BASE="http://127.0.0.1:8778"
OUT=os.path.join(ROOT,".diag","bisect"); os.makedirs(OUT,exist_ok=True)

def build(commit, name):
    """在 Output 下建 gallery_ver_<commit> 目录"""
    d=os.path.join(ROOT,"Output","gv_"+commit.replace('/','_'))
    if os.path.isdir(d): shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    r=subprocess.run(["git","show",f"{commit}:gallery_src/index.html"],cwd=ROOT,capture_output=True)
    if r.returncode!=0: return None
    open(os.path.join(d,"index.html"),"wb").write(r.stdout)
    # 链接运行目录的 vendor 与 json（同目录相对引用）
    src=os.path.join(ROOT,"Output","gallery_v2")
    for item in os.listdir(src):
        s=os.path.join(src,item); t=os.path.join(d,item)
        if item=="index.html": continue
        if os.path.isdir(s):
            subprocess.run(["cmd","/c","mklink","/J",t,s],capture_output=True)
        elif item.endswith((".json",".css")):
            try: shutil.copy2(s,t)
            except Exception: pass
    return d

def shoot(commit, d):
    url=f"{BASE}/gv_{commit.replace('/','_')}/?ship=ougen_8"
    pg=poc_cdp.open_poc_page(url,win=(1400,1000),tag="bs"+commit[:4])
    try:
        for i in range(50):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(50):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2)
        from PIL import Image, ImageDraw
        ims=[]
        for v in (0,10,20):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=%s;return 1})()"%v)
            time.sleep(0.9)
            raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
            p=os.path.join(OUT,f"{commit}_v{v}.png")
            open(p,"wb").write(base64.b64decode(raw["data"]))
            im=Image.open(p).convert("RGB"); w,h=im.size; k=300.0/max(w,h)
            im=im.resize((int(w*k),int(h*k)),Image.LANCZOS)
            ims.append((im,"%s v=%d"%(commit,v)))
        cw=max(i.size[0] for i,_ in ims); ch=max(i.size[1] for i,_ in ims)
        sheet=Image.new("RGB",(3*(cw+4)+4,ch+22+4),(24,26,32)); d2=ImageDraw.Draw(sheet)
        for n,(im,l) in enumerate(ims):
            x=4+n*(cw+4); sheet.paste(im,(x,4)); d2.text((x+3,ch+8),l,fill=(230,230,235))
        out=os.path.join(OUT,f"{commit}_compare.jpg"); sheet.save(out,"JPEG",quality=84)
        return out
    finally: pg.close()

def main():
    for commit,name in VERSIONS:
        d=build(commit,name)
        if not d: print(commit,"导出失败"); continue
        try:
            out=shoot(commit,d)
            print(f"{commit} {name} → {out}")
        except Exception as e:
            print(f"{commit} {name} → ERR {e}")

if __name__=="__main__": main()