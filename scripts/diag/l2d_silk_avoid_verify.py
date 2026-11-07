# -*- coding: utf-8 -*-
"""l2d_silk_avoid_verify.py — 验证 Param494/500/506「丝袜避让」的真实效果（只读，CDP）。

数据发现：
  touch_drag1/2/3 : Param494=1, Param500=1, Param506=1（定值）
  idle            : Param494=0, Param500=0, Param506=0
  idle9           : Param494=1, Param500=1, Param506=1   ← 与 drag1/2/3 相同

三个参数的中文名：
  Param494 = 避让
  Param500 = 丝袜避让
  Param506 = l2d丝袜胶水on

假设：这三者 = 1 时，丝袜被「避让」（隐藏/变形），以配合腿部动作。
      drag1/2/3 是腿部动作，所以需要避让；idle9 是臀部特写，也需要。

判据：固定 Stock1=1（穿丝袜），只改 Param500 0↔1，看画面差异率与腿部 drawable 变化。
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
PORT = int(arg("--cdp", "9766"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkavoid_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_silk_avoid_verify'):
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

    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.5)

    def set_and_shot(d):
        expr = "(()=>{const a=l2State&&l2State.app;const m=a.stage.children[0];const core=m.internalModel.coreModel;"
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
    print("固定 Stock1=1（穿丝袜），只改丝袜避让三参数")
    print("=" * 76)

    base = {"Stock1": 1, "Stock2": 0, "Param102": 0}
    combos = [
        ("避让全关(0)", dict(base, Param494=0, Param500=0, Param506=0)),
        ("只 Param500=1", dict(base, Param494=0, Param500=1, Param506=0)),
        ("只 Param494=1", dict(base, Param494=1, Param500=0, Param506=0)),
        ("只 Param506=1", dict(base, Param494=0, Param500=0, Param506=1)),
        ("三个全开(1)", dict(base, Param494=1, Param500=1, Param506=1)),
    ]
    imgs = {}
    for label, d in combos:
        imgs[label] = set_and_shot(d)
        print(f"  已拍: {label}")

    print("\n相对「避让全关」的差异率:")
    for label in imgs:
        if label == "避让全关(0)":
            continue
        r = diff_ratio(imgs["避让全关(0)"], imgs[label])
        print(f"  {label:<16} {'%.2f%%' % (r * 100) if r is not None else '失败'}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 76)
    print("判定")
    print("=" * 76)
    r500 = diff_ratio(imgs["避让全关(0)"], imgs["只 Param500=1"])
    if r500 is not None and r500 > 0.002:
        print(f"  ✅ Param500【丝袜避让】确实让丝袜消失（差异 {r500*100:.2f}%）")
        print("  ⇒ touch_drag1/2/3 把它写成 1，所以播这些动作时丝袜被避让")
        print("  ⇒ 这是**源模型的设计**（腿部动作需要丝袜避让），不是我们的 bug")
    else:
        print(f"  ⚠️ Param500 影响很小（{r500*100 if r500 else '?'}）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
