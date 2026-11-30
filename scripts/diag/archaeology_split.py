# -*- coding: utf-8 -*-
"""版本考古：把历史各版本的 index.html 单独部署并截图，找出分屏效果从哪一版消失。

思路：分屏配置（Param373）从未变过，但取景/构图代码改过多轮。
用 git show <commit>:gallery_src/index.html 导出到临时目录，
配同一份 vendor/Output，逐个截图对比 Param373=0 vs 10。

用法：py -3 scripts/diag/archaeology_split.py
"""
import base64, os, shutil, subprocess, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

COMMITS=[
    ("c47cf59","最初实现"),
    ("3970cbe","16:9虚拟画布"),
    ("a28c4ac","贴边构图"),
    ("b29f70d","回滚l2d_shift"),
    ("HEAD","当前"),
]
WORK=os.path.join(ROOT,".diag","arch")
OUT=os.path.join(ROOT,".diag","arch_shots")
os.makedirs(OUT,exist_ok=True)
PORT=8799

def main():
    os.makedirs(WORK,exist_ok=True)
    from PIL import Image, ImageDraw
    rows=[]
    for commit,label in COMMITS:
        d=os.path.join(WORK,commit.replace('/','_'))
        if os.path.isdir(d): shutil.rmtree(d)
        os.makedirs(d)
        # 导出该版本 index.html
        r=subprocess.run(["git","show",f"{commit}:gallery_src/index.html"],
                         cwd=ROOT,capture_output=True)
        if r.returncode!=0:
            print(commit,"导出失败"); continue
        open(os.path.join(d,"index.html"),"wb").write(r.stdout)
        # 软链 vendor 与数据（用 junction 或直接复制目录结构）
        for item in ("vendor","theme.css","_gallery_server.py"):
            src=os.path.join(ROOT,"Output","gallery_v2",item)
            if os.path.exists(src):
                dst=os.path.join(d,item)
                if os.path.isdir(src):
                    subprocess.run(["cmd","/c","mklink","/J",dst,src],capture_output=True)
                else:
                    try: shutil.copy2(src,dst)
                    except Exception: pass
        print(f"--- {commit} {label} ---")
        # 启动临时服务器
        srv=subprocess.Popen(["py","-3","-m","http.server",str(PORT)],cwd=os.path.join(ROOT,"Output"),
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        try:
            # 访问：/gallery_v2_variant/... 不行，得映射。改用 file 相对路径：临时目录在 .diag 下
            # 直接用 Output/gallery_v2 的服务器，但 index 已换 → 改为写到 Output 下一个临时子目录
            pass
        finally:
            srv.terminate()
    print("本方法的服务器映射方案需重做，见下一步")

if __name__=="__main__": main()