# -*- coding: utf-8 -*-
"""l2d_manual_param_pixel.py — 最小实验：手动设参数能否改变画面（只读）。

前面所有探针都在纠缠「跟随有没有生效」，但漏了一个更基础的问题：
**这个模型的 ParamAngleX 到底影不影响画面？**

如果手动把 ParamAngleX 从 -30 设到 +30，画面都**完全不变**，
那三层跟随「看起来没效果」就是**模型本身如此**，不是代码问题。

判据：
  A 冻结动画/呼吸/物理后，设 ParamAngleX=-30 截图，设 +30 截图 → 差异率
  B 同上但用 ParamEyeBallX（-1 / +1）→ 差异率
  C 同上但用 ParamBodyAngleX（-10 / +10）→ 差异率
  三个参数里只要有一个能让画面变，就说明「写入通路正常」，
  其余不动的就是「该参数对此模型无视觉影响」。

用法: py -3 scripts/diag/l2d_manual_param_pixel.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9700"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_manualpx_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_manual_param_pixel'):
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

    # 完全冻结：停 ticker，自己手动 update
    print("冻结渲染循环（停 ticker，改为手动 update）")
    fr = ev("""(()=>{
      try{
        const a=l2State&&l2State.app;
        a.ticker.stop();
        return {ok:true};
      }catch(e){ return {ok:false,err:String(e).slice(0,80)}; }
    })()""")
    print(f"  {json.dumps(fr, ensure_ascii=False)}")
    time.sleep(0.5)

    def set_and_shot(pid, val):
        """手动设参数 → update → 渲染 → 截图（全同步，无竞态）。"""
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
          const im=m&&m.internalModel, core=im&&im.coreModel;
          try{ core.setParameterValueById(%s, %s); }catch(e){}
          try{
            const ix=core.getParameterIndex(%s);
            if(ix>=0&&core._savedParameters) core._savedParameters[ix]=%s;
          }catch(e){}
          try{ core.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true;
        })()""" % (json.dumps(pid), val, json.dumps(pid), val))
        time.sleep(0.35)
        return shot()

    print("\n" + "=" * 76)
    print("逐个参数：设 min / max，比对画面")
    print("=" * 76)
    TESTS = [("ParamAngleX", -30, 30),
             ("ParamBodyAngleX", -10, 10),
             ("ParamEyeBallX", -1, 1),
             ("ParamAngleY", -30, 30)]

    results = {}
    for pid, lo, hi in TESTS:
        A = set_and_shot(pid, lo)
        B = set_and_shot(pid, hi)
        r = diff_ratio(A, B) if (A and B) else None
        results[pid] = r
        print(f"  {pid:<18} [{lo:>4} → {hi:>4}]  差异率 "
              f"{'%.2f%%' % (r * 100) if r is not None else '解析失败'}")

    # 恢复
    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 76)
    print("判定")
    print("=" * 76)
    any_changed = False
    for pid, r in results.items():
        if r is None:
            continue
        mark = "✅ 影响画面" if r > 0.002 else "⚠️ 不影响画面"
        if r > 0.002:
            any_changed = True
        print(f"  {pid:<18} {mark}  ({r*100:.2f}%)")

    if any_changed:
        print("\n  ✅ 写入通路正常（至少一个参数能改变画面）")
        print("     ⇒ 三层跟随若有参数不动，是**该参数对此模型无视觉影响**，不是代码问题")
    else:
        print("\n  ❌ 所有参数都不改变画面 ⇒ 截图或渲染通路有问题，需继续查")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
