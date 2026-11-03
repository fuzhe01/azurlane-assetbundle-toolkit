# -*- coding: utf-8 -*-
"""l2d_silk_pure_ab2.py — 正确冻结：停 ticker + 手动 render（只读，CDP）。

为什么上一版失败：
  `e._motion._currentTime` 是 undefined（结构不同）⇒ 异常 ⇒ 冻结没生效
  ⇒ ticker 还在跑 ⇒ 两次截图间隔画面在动 ⇒ 80% 全是运动噪声

§195 早就记过的正确做法（我又忘了）：
  停 ticker → 改参数 → core.update() + renderer.render(stage) → 截图
  停 ticker 后不会有 loadParameters 复原，所以直接改当前值即可。

阴性对照：
  · ParamAngleZ 应该显著改变画面（证明「改参数能看到变化」这条通路有效）
  · 若阴性对照也是 0 ⇒ 探针坏了，全部数据不可信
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
PORT = int(arg("--cdp", "10133"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkpure2_{PORT}")


def main():
    ps = "$ErrorActionPreference='SilentlyContinue';Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE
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

    def rpc(method, params, timeout=180):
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

    def ev(expr, timeout=300):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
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

    RENDER = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      try{ c.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){}
      return true;
    })()"""

    def change_and_shot(pairs):
        """停 ticker 后：改参数 → update → render → 截图"""
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const P=%s;
          for(const [p,v] of P){
            try{ c.setParameterValueById(p, v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          return true;
        })()""" % json.dumps(pairs))
        time.sleep(0.12)
        ev(RENDER)
        time.sleep(0.18)
        img = shot()
        vals = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const out={};
          for(const p of %s){ try{ out[p]=+c.getParameterValueById(p).toFixed(3); }catch(e){ out[p]=null; } }
          return out;
        })()""" % json.dumps([p for p, _v in pairs]))
        return img, vals

    print("=" * 92)
    print("停 ticker → 改参数 → update+render → 截图（§195 的正确做法）")
    print("=" * 92)

    for grp in ("touch_drag1", "touch_drag2", "touch_drag3", "idle"):
        print(f"\n【{grp}】")
        # 播到固定进度
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.2)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(1.4)

        # **停 ticker**（这是关键，之前忘了）
        st = ev("""(()=>{ try{
          const a=l2State&&l2State.app;
          a.ticker.stop();
          return {stopped:true, tickerRunning:a.ticker.started};
        }catch(e){ return {stopped:false, err:String(e).slice(0,60)}; } })()""")
        print(f"  停 ticker: {json.dumps(st, ensure_ascii=False)}")
        time.sleep(0.3)

        # 静置确认：不改任何东西，连拍两张，差异应 ≈ 0
        imgS1 = shot()
        time.sleep(0.25)
        imgS2 = shot()
        d_static = diff_ratio(imgS1, imgS2)
        print(f"  静置自检（连拍两张应≈0）: "
              f"{'%.3f%%' % (d_static*100) if d_static is not None else '?'}")
        if d_static is not None and d_static > 0.005:
            print(f"  ⚠️ 画面仍在动（{d_static*100:.2f}%）⇒ 冻结不彻底，本组数据不可信")
            ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
            continue

        # 穿丝袜
        imgOn, valsOn = change_and_shot([["Stock1", 0], ["Stock2", 0]])
        # 脱丝袜
        imgOff, valsOff = change_and_shot([["Stock1", 0], ["Stock2", 1]])
        # 阴性对照（从脱再改 AngleZ）
        imgCtl, valsCtl = change_and_shot([["Stock1", 0], ["Stock2", 1], ["ParamAngleZ", 25]])

        print(f"  穿: {json.dumps(valsOn, ensure_ascii=False)}")
        print(f"  脱: {json.dumps(valsOff, ensure_ascii=False)}")
        d_silk = diff_ratio(imgOn, imgOff)
        d_ctl = diff_ratio(imgOff, imgCtl)
        print(f"  【主实验】穿 vs 脱    : "
              f"{'%.3f%%' % (d_silk*100) if d_silk is not None else '?'}")
        print(f"  【阴性对照】+AngleZ   : "
              f"{'%.3f%%' % (d_ctl*100) if d_ctl is not None else '?'}")

        if d_silk is not None and d_ctl is not None:
            ctl_ok = d_ctl > 0.005
            if not ctl_ok:
                print(f"  ❌ 阴性对照无效（{d_ctl*100:.3f}%）⇒ 探针通路坏了，数据不可信")
            elif d_silk > 0.003:
                print(f"  ✅ **丝袜改变这个动作的画面**（{d_silk*100:.2f}%，对照 {d_ctl*100:.2f}%）")
            else:
                print(f"  🔴 **丝袜几乎不影响画面**（{d_silk*100:.3f}%，对照 {d_ctl*100:.2f}%）")
                print(f"     ⇒ **固定播放成立！这就是 T1 的铁证**")

        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
        time.sleep(0.3)

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())