# -*- coding: utf-8 -*-
"""l2d_look_pixel_probe2.py — 用 CDP 截图 + **像素差异率**验证三层跟随（只读）。

踩过的三个探针坑（都记在这里，避免重犯）：
  ① 用 `canvas.toDataURL()` 截图 —— WebGL 无 preserveDrawingBuffer，
     拿到空/旧内容 ⇒ 5 帧全同、设 -30/+30 也"相同"。**探针 bug，不是产品缺陷**。
  ② 截整页 —— 页面动画/滚动干扰，实验组 595KB/394KB、对照组 1071KB/1011KB 全在变。
  ③ 只比哈希 —— headless 下抗锯齿/亚像素抖动会让哈希变但内容几乎一样
     （四张图 959669/961630/961515/960630 字节，哈希全不同）。

正确做法：
  · CDP `Page.captureScreenshot` + `clip` 只截画布
  · 先冻结 idle 呼吸与动作
  · 用 **像素差异率**（不同像素占比）判定，不用哈希

判据：
  实验组（OPT.eye=true）：左下 vs 右上 差异率 > 阈值
  对照组（OPT.eye=false）：同一对位置 差异率 ≈ 0
  两者必须**同时成立**才算有区分力。

用法: py -3 scripts/diag/l2d_look_pixel_probe2.py --port 8777 --ship ougen_8
"""
import base64
import io
import json
import os
import struct
import subprocess
import sys
import time
import urllib.request
import zlib

sys.stdout.reconfigure(encoding="utf-8")
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as _paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME


def png_pixels(raw):
    """解 PNG 到 (w, h, RGB 字节串)。只用 zlib + struct，不引第三方。"""
    if not raw or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bitdepth = colortype = None
    idat = b""
    while pos < len(raw):
        ln = struct.unpack(">I", raw[pos:pos + 4])[0]
        typ = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bitdepth, colortype = struct.unpack(">IIBB", data[:10])
        elif typ == b"IDAT":
            idat += data
        elif typ == b"IEND":
            break
        pos += 12 + ln
    if w is None or bitdepth != 8:
        return None
    try:
        dec = zlib.decompress(idat)
    except Exception:
        return None
    ch = {0: 1, 2: 3, 4: 2, 6: 4}.get(colortype)
    if not ch:
        return None
    stride = w * ch
    out = bytearray()
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        if p >= len(dec):
            break
        f = dec[p]; p += 1
        line = bytearray(dec[p:p + stride]); p += stride
        if f == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out += line
        prev = line
    return (w, h, ch, bytes(out))


def diff_ratio(a, b, tol=8):
    """两张 PNG 的像素差异率（任一通道差 > tol 记为不同）。"""
    pa, pb = png_pixels(a), png_pixels(b)
    if not pa or not pb:
        return None
    if pa[0] != pb[0] or pa[1] != pb[1]:
        return None
    w, h, ch, da = pa
    _, _, _, db = pb
    n = w * h
    if n == 0:
        return None
    diff = 0
    for i in range(0, min(len(da), len(db)), ch):
        for k in range(min(ch, 3)):
            if abs(da[i + k] - db[i + k]) > tol:
                diff += 1
                break
    return diff / n


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9699"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_lookpx2_{PORT}")


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    url = f"http://127.0.0.1:{SRV}/gallery_v2/index.html?ship={SHIP}&_t={int(time.time()*1000)}"
    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" in t.get("url", "") and t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 连不上 CDP")
        return 2

    _id = [0]

    def rpc(method, params, timeout=90):
        _id[0] += 1
        mid = _id[0]
        ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def ev(expr, timeout=90):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
        return r.get("result", {}).get("value")

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(90):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2

    def shot():
        r = rpc("Page.captureScreenshot", {
            "format": "png", "fromSurface": True,
            "clip": {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"],
                     "scale": 1}})
        if not r or "data" not in r:
            return None
        return base64.b64decode(r["data"])

    def move_to(fx, fy):
        mx = box["x"] + box["w"] * fx
        my = box["y"] + box["h"] * fy
        for _ in range(3):
            rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": mx, "y": my,
                                             "button": "none", "buttons": 0})
            time.sleep(0.12)

    # 冻结动画（否则每帧都在变，判据无区分力）
    frozen = ev("""(()=>{
      try{
        const a=l2State&&l2State.app;
        const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
        const im=m&&m.internalModel, mm=im&&im.motionManager;
        try{ mm&&mm.stopAllMotions&&mm.stopAllMotions(); }catch(e){}
        try{ if(im&&im.breath){ im.breath.updateParameters=function(){}; } }catch(e){}
        try{ if(im&&im.eyeBlink){ im.eyeBlink.updateParameters=function(){}; } }catch(e){}
        try{ if(im&&im.physics){ im.physics.evaluate=function(){}; } }catch(e){}
        return {ok:true};
      }catch(e){ return {ok:false, err:String(e).slice(0,80)}; }
    })()""")
    print(f"冻结动画/呼吸/物理: {json.dumps(frozen, ensure_ascii=False)}")
    time.sleep(0.8)

    # ===== 实验组 =====
    print("\n" + "=" * 72)
    print("实验组：OPT.eye = true")
    print("=" * 72)
    ev("(()=>{ try{ OPT.eye=true; paintOpt(); }catch(e){} return true; })()")
    time.sleep(0.4)
    move_to(0.12, 0.88); time.sleep(1.0)
    A = shot()
    stA = ev("(()=>{const t=window.__eyeT;return t?{x:+t.x.toFixed(2),y:+t.y.toFixed(2)}:null;})()")
    move_to(0.88, 0.12); time.sleep(1.0)
    B = shot()
    stB = ev("(()=>{const t=window.__eyeT;return t?{x:+t.x.toFixed(2),y:+t.y.toFixed(2)}:null;})()")
    print(f"  左下 eyeT={json.dumps(stA)}  右上 eyeT={json.dumps(stB)}")

    # ===== 对照组 =====
    print("\n" + "=" * 72)
    print("对照组：OPT.eye = false")
    print("=" * 72)
    ev("(()=>{ try{ OPT.eye=false; paintOpt(); }catch(e){} return true; })()")
    time.sleep(0.8)
    move_to(0.12, 0.88); time.sleep(1.0)
    C = shot()
    move_to(0.88, 0.12); time.sleep(1.0)
    D = shot()

    ev("(()=>{ try{ OPT.eye=true; paintOpt(); }catch(e){} return true; })()")

    print("\n" + "=" * 72)
    print("像素差异率")
    print("=" * 72)
    r_exp = diff_ratio(A, B) if (A and B) else None
    r_ctl = diff_ratio(C, D) if (C and D) else None
    print(f"  实验组（eye=true）  左下 vs 右上: "
          f"{'%.2f%%' % (r_exp * 100) if r_exp is not None else '解析失败'}")
    print(f"  对照组（eye=false） 左下 vs 右上: "
          f"{'%.2f%%' % (r_ctl * 100) if r_ctl is not None else '解析失败'}")

    print("\n" + "=" * 72)
    print("判定")
    print("=" * 72)
    TH = 0.002   # 0.2% 像素不同才算「真的变了」
    if r_exp is None or r_ctl is None:
        print("  ❌ 截图解析失败")
        rc = 1
    elif r_exp > TH and r_ctl <= TH:
        print(f"  ✅ 三层跟随生效：实验组 {r_exp*100:.2f}% > 阈值 {TH*100:.1f}%，"
              f"对照组 {r_ctl*100:.2f}% ≈ 0")
        rc = 0
    elif r_exp <= TH:
        print(f"  ❌ 三层跟随未改变画面（实验组仅 {r_exp*100:.2f}%）")
        rc = 1
    else:
        print(f"  ⚠️ 对照组也在变（{r_ctl*100:.2f}%）⇒ 干扰未排除，判据无效")
        rc = 1

    ws.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
