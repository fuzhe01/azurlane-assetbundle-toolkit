# -*- coding: utf-8 -*-
"""l2d_dress_keep_final.py — 丝袜保留的最终验证（只读，CDP，像素级）。

前面失败的原因：所有探针都在看「参数值」，但参数回读会被 loadParameters 复原，
看不出真假。本探针用**像素差异率**判断「穿丝袜 vs 没穿」在画面上是否不同，
再判断「播完动作后」的画面更接近哪一边。

判据（三帧比对）：
  A = Stock1=1（穿丝袜）静置
  B = Stock1=0（没穿）静置
  C = Stock1=1 然后播 touch_idle4，播完后
  若 A 与 B 差异显著（说明丝袜确实影响画面），
  且 C 更接近 A 而不是 B ⇒ 丝袜被保住了。

用法: py -3 scripts/diag/l2d_dress_keep_final.py --port 8777 --ship ougen_8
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


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9733"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dressfinal_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_dress_keep_final'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    def ev(expr, timeout=120):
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
        return base64.b64decode(r["data"]) if (r and "data" in r) else None

    # 停掉自动播放，避免动作干扰
    ev("""(()=>{
      try{
        const a=l2State&&l2State.app;
        const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
        const mm=m&&m.internalModel&&m.internalModel.motionManager;
        try{ mm&&mm.stopAllMotions&&mm.stopAllMotions(); }catch(e){}
        return true;
      }catch(e){ return false; }
    })()""")
    time.sleep(0.6)

    def set_stock(v):
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
          const core=m.internalModel.coreModel;
          try{ core.setParameterValueById('Stock1', %s); }catch(e){}
          try{ const ix=core.getParameterIndex('Stock1');
               if(ix>=0&&core._savedParameters) core._savedParameters[ix]=%s; }catch(e){}
          try{ core.update(); }catch(e){}
          return true;
        })()""" % (v, v))
        time.sleep(0.7)

    print("=" * 70)
    print("A：Stock1 = 1（穿丝袜）")
    print("=" * 70)
    set_stock(1)
    A = shot()

    print("B：Stock1 = 0（不穿）")
    set_stock(0)
    B = shot()

    ab = diff_ratio(A, B)
    print(f"  A vs B 差异率: {'%.2f%%' % (ab * 100) if ab is not None else '失败'}")
    if ab is None or ab < 0.002:
        print("\n  ⚠️ 穿/不穿丝袜画面差异太小 ⇒ 这个模型的 Stock1 对画面影响有限，")
        print("     本判据无法用于验证「保留」")
        ws.close()
        return 0

    print("\n" + "=" * 70)
    print("C：Stock1=1 → 播 touch_idle4 → 播完后截图")
    print("=" * 70)
    set_stock(1)
    ev("""(()=>{ try{ window.__l2play&&window.__l2play('touch_idle4'); }catch(e){} return true; })()""")
    time.sleep(3.5)   # 等动作播完 + 回落
    C = shot()

    ca = diff_ratio(C, A)
    cb = diff_ratio(C, B)
    print(f"  C vs A（穿丝袜）: {'%.2f%%' % (ca * 100) if ca is not None else '失败'}")
    print(f"  C vs B（没穿）  : {'%.2f%%' % (cb * 100) if cb is not None else '失败'}")

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if ca is None or cb is None:
        print("  ❌ 解析失败")
        rc = 1
    elif ca < cb:
        print(f"  ✅ 播完动作后更接近「穿丝袜」状态（{ca*100:.2f}% < {cb*100:.2f}%）")
        print("     ⇒ 丝袜被保住了")
        rc = 0
    else:
        print(f"  ❌ 播完动作后更接近「没穿」状态（{ca*100:.2f}% > {cb*100:.2f}%）")
        print("     ⇒ 丝袜仍被清掉")
        rc = 1

    ws.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
