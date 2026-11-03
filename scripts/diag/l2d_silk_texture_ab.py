# -*- coding: utf-8 -*-
"""l2d_silk_texture_ab.py — 丝袜/裸腿两种状态**到底长什么样**（只读，CDP + 出图）。

机制已确认：Stock2=0/1 各改变 23 件（右腿/左腿/小腿/裸足互换）。
但用户说"完全一样"。要判断是：
  A 差异本来就细微（贴图互换，轮廓重合）⇒ 视觉正常，只是不明显
  B 差异不该这么小（本该整条腿变丝袜）⇒ 还有件没接上

做法：截两张图，**裁到大腿区域**，输出：
  · 整图差异率
  · 大腿区域差异率
  · 保存对比图（供用户直接看）
"""
import base64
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
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11100
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silktx_{PORT}")
OUTDIR = os.path.join(ROOT, ".diag", "silk_ab")


def png_pixels(raw):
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
    pa, pb = png_pixels(a), png_pixels(b)
    if not pa or not pb or pa[0] != pb[0] or pa[1] != pb[1]:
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


def diff_bbox(a, b, tol=8):
    """返回差异像素的包围盒 + 比例（0..1 相对图尺寸）。"""
    pa, pb = png_pixels(a), png_pixels(b)
    if not pa or not pb:
        return None
    w, h, ch, da = pa
    _, _, _, db = pb
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    cnt = 0
    for y in range(h):
        row = y * w * ch
        for x in range(w):
            off = row + x * ch
            for k in range(min(ch, 3)):
                if abs(da[off + k] - db[off + k]) > tol:
                    cnt += 1
                    if x < x0: x0 = x
                    if x > x1: x1 = x
                    if y < y0: y0 = y
                    if y > y1: y1 = y
                    break
    if cnt == 0:
        return {"cnt": 0}
    return {"cnt": cnt, "ratio": cnt / (w * h),
            "bbox_rel": [round(x0 / w, 3), round(y0 / h, 3),
                         round(x1 / w, 3), round(y1 / h, 3)],
            "bbox_px": [x0, y0, x1, y1], "w": w, "h": h}


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 无 CDP")
        return 2

    _id = [0]

    def rpc(method, params=None, timeout=180):
        _id[0] += 1
        mid = _id[0]
        d = {"id": mid, "method": method}
        if params:
            d["params"] = params
        ws.send(json.dumps(d))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def ev(expr, timeout=300):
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
    for _ in range(120):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(3.0)
    print("== 模型就绪\n")

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")

    def shot():
        r = rpc("Page.captureScreenshot", {"format": "png", "fromSurface": True,
                                          "clip": {"x": box["x"], "y": box["y"],
                                                   "width": box["w"], "height": box["h"],
                                                   "scale": 1}})
        return base64.b64decode(r["data"]) if (r and "data" in r) else None

    def setv(pairs):
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          for(const [p,v] of %s){
            try{ c.setParameterValueById(p, v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true; })()""" % json.dumps(pairs))
        time.sleep(0.3)

    # idle 态冻结（用 idle 而不是 drag1，避免动作姿态干扰）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.6)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    setv([["Stock1", 0], ["Stock2", 0], ["Param500", 0]])
    imgOn = shot()
    setv([["Stock1", 0], ["Stock2", 1], ["Param500", 0]])
    imgOff = shot()
    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    with open(os.path.join(OUTDIR, "silk_ON.png"), "wb") as f:
        f.write(imgOn or b"")
    with open(os.path.join(OUTDIR, "silk_OFF.png"), "wb") as f:
        f.write(imgOff or b"")

    d = diff_ratio(imgOn, imgOff)
    bb = diff_bbox(imgOn, imgOff)

    print("=" * 92)
    print("穿丝袜(Stock2=0) vs 脱丝袜(Stock2=1) —— idle 姿态")
    print("=" * 92)
    print(f"  整图差异率: {'%.3f%%' % (d*100) if d is not None else '?'}")
    if bb:
        print(f"  差异像素数: {bb.get('cnt')}")
        print(f"  差异集中区域（相对比例）: {bb.get('bbox_rel')}")
        print(f"  ⇒ 差异在整图的这一块里（x0,y0,x1,y1 = 0..1）")
    print(f"\n  图片已存: {OUTDIR}")
    print(f"    silk_ON.png  （穿丝袜）")
    print(f"    silk_OFF.png （脱丝袜）")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    if d is None:
        print("  ? 无法计算")
    elif d > 0.05:
        print(f"  ✅ 差异 {d*100:.1f}%，**很显著** ⇒ 丝袜切换视觉正常")
        print("     ⇒ 用户看到「一样」可能是页面缓存，或点了别的区")
    elif d > 0.005:
        print(f"  ⚠️ 差异 {d*100:.2f}%，**有但不明显**")
        print(f"     ⇒ 差异集中区域 {bb.get('bbox_rel') if bb else '?'}")
        print(f"     ⇒ 这就是「肉眼看像一样」的量化解释")
    else:
        print(f"  🔴 差异仅 {d*100:.3f}%，**几乎不可见** ⇒ 需要查为何这么小")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())