# -*- coding: utf-8 -*-
"""l2d_param102_verify.py — 验证 Param102【丝袜切换】是否控制丝袜（只读，CDP）。

用户报告：「在 Stock1 ▸ on 的情况下触发 touch_drag1/2/3，
这三个动作都播的是**不穿丝袜**时候的动画，播完后丝袜还在。」

数据层发现（`l2d_drag123_probe.py`）：
  · `Stock1`/`Stock2` 在 touch_drag1/2/3 里**没有曲线**（已被我的修复排除）✓
  · 但 `Param102`【丝袜切换】在 touch_drag1 与 touch_drag3 里**仍有定值 0**
  · `idle` / `touch_idle14` 里 Param102 也是定值 0

假设：`Param102` 才是「丝袜整体切换」，它 = 0 时模型处于「无丝袜」形态，
      动作曲线里的腿部顶点/贴图就是按无丝袜烘焙的。

判据：运行时把 Param102 设 0 / 1，看画面差异率；
      再配合 Stock1=1，看是否有组合效应。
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
PORT = int(arg("--cdp", "9755"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_p102_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_param102_verify'):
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

    # 停 ticker，手动控制
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.5)

    def set_params(d):
        """设一组参数 → update → render → 截图。"""
        expr = "(()=>{" + \
               "const a=l2State&&l2State.app;" + \
               "const m=a.stage.children[0];const core=m.internalModel.coreModel;"
        for k, v in d.items():
            expr += "try{core.setParameterValueById(%s,%s);}catch(e){}" % (json.dumps(k), v)
            expr += ("try{const ix=core.getParameterIndex(%s);"
                     "if(ix>=0&&core._savedParameters)core._savedParameters[ix]=%s;}catch(e){}"
                     % (json.dumps(k), v))
        expr += ("try{core.update();}catch(e){}"
                 "try{a.renderer.render(a.stage);}catch(e){}return true;})()")
        ev(expr)
        time.sleep(0.4)
        return shot()

    print("=" * 76)
    print("Param102【丝袜切换】的作用")
    print("=" * 76)

    combos = [
        ("Stock1=0, Param102=0", {"Stock1": 0, "Stock2": 0, "Param102": 0}),
        ("Stock1=1, Param102=0", {"Stock1": 1, "Stock2": 0, "Param102": 0}),
        ("Stock1=0, Param102=1", {"Stock1": 0, "Stock2": 0, "Param102": 1}),
        ("Stock1=1, Param102=1", {"Stock1": 1, "Stock2": 0, "Param102": 1}),
        ("Stock2=1, Param102=0", {"Stock1": 0, "Stock2": 1, "Param102": 0}),
    ]
    imgs = {}
    for label, d in combos:
        imgs[label] = set_params(d)
        print(f"  已拍: {label}")

    print("\n两两差异率:")
    keys = list(imgs)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            r = diff_ratio(imgs[keys[i]], imgs[keys[j]])
            if r is not None and r > 0.001:
                print(f"  {keys[i]:<24} vs {keys[j]:<24} {r*100:>6.2f}%")
            elif r is not None:
                print(f"  {keys[i]:<24} vs {keys[j]:<24}   0.00%（相同）")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 76)
    print("判定")
    print("=" * 76)
    r01 = diff_ratio(imgs["Stock1=0, Param102=0"], imgs["Stock1=0, Param102=1"])
    r10 = diff_ratio(imgs["Stock1=1, Param102=0"], imgs["Stock1=1, Param102=1"])
    if r01 is not None and r01 > 0.002:
        print(f"  ✅ Param102 单独就能改画面（{r01*100:.2f}%）⇒ 它是丝袜总开关")
    else:
        print(f"  ⚠️ Param102 改画面很小（{r01*100:.2f}% if r01 else '?'）")
    if r10 is not None:
        print(f"  Stock1=1 时改 Param102 的差异: {r10*100:.2f}%")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
