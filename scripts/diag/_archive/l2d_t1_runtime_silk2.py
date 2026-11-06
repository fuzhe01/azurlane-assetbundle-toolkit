# -*- coding: utf-8 -*-
"""l2d_t1_runtime_silk2.py — T1 修正版：捕捉动作**播放中**的状态（只读，CDP）。

上一版问题：
  `cg` 显示 `idle` 而不是 `touch_dragN` ⇒ 动作**已经播完**（等了 4.5s 太久）
  ⇒ 采到的是「播完后回到 idle」的画面，不是动作播放中的画面
  ⇒ `touch_drag1 差异 80.69%` 是两组 **idle 状态不同**造成的，不是动作差异

本版：
  ① 用 `mm.state.currentGroup` 轮询确认**确实在播该动作**
  ② 在动作播放期间**多点采样**（每 300ms 一次），取其中值
  ③ 穿/脱两组用完全相同的采样时刻，保证可比

判据：
  · 若穿/脱丝袜在动作播放中画面**相同** ⇒ 固定播放（用户描述成立）
  · 若有差异 ⇒ 至少部分随丝袜状态变化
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
PORT = int(arg("--cdp", "10023"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1rt2_{PORT}")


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

    def rpc(method, params, timeout=120):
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

    def ev(expr, timeout=180):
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

    def curGroup():
        return ev("""(()=>{try{
          const a=l2State&&l2State.app;
          return (a.stage.children[0].internalModel.motionManager.state.currentGroup)||null;
        }catch(e){ return null; } })()""")

    def set_silk(on):
        vals = [["Stock1", 0], ["Stock2", 0]] if on else [["Stock1", 0], ["Stock2", 1]]
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          for(const [p,v] of %s){
            try{ c.setParameterValueById(p,v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters) c._savedParameters[i]=v; }catch(e){}
          }
          try{ c.update(); }catch(e){} return true; })()""" % json.dumps(vals))
        time.sleep(0.4)

    def probe_group(grp):
        """播 grp，在**播放中**多点采样。返回 (frames, states, sawTarget)"""
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.0)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        frames, states, saw = [], [], False
        for i in range(10):
            time.sleep(0.25)
            cg = curGroup()
            if cg == grp:
                saw = True
                frames.append(shot())
                states.append(ev("""(()=>{
                  const a=l2State&&l2State.app;
                  const c=a.stage.children[0].internalModel.coreModel;
                  const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
                  const OP=(i)=>{ try{
                    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
                      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
                    }}catch(e){} return null; };
                  return {cg:(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null,
                          Stock1:g('Stock1'), Stock2:g('Stock2'),
                          p500:g('Param500'), p506:g('Param506'),
                          d733:OP(733), d569:OP(569), d562:OP(562)};
                })()"""))
        return frames, states, saw

    print("=" * 92)
    print("核心验证：动作**播放中**，穿丝袜 vs 脱丝袜，画面是否不同？")
    print("=" * 92)

    results = {}
    for grp in ("touch_drag1", "touch_drag2", "touch_drag3"):
        print(f"\n【{grp}】")

        set_silk(True)
        fA, sA, sawA = probe_group(grp)
        print(f"  穿丝袜: 采到 {len(fA)} 帧, 见到目标组={sawA}")
        if sA:
            print(f"    首帧状态: {json.dumps(sA[0], ensure_ascii=False)}")

        set_silk(False)
        fB, sB, sawB = probe_group(grp)
        print(f"  脱丝袜: 采到 {len(fB)} 帧, 见到目标组={sawB}")
        if sB:
            print(f"    首帧状态: {json.dumps(sB[0], ensure_ascii=False)}")

        if not sawA or not sawB:
            print(f"  ⚠️ 未能捕捉到 {grp} 播放中的帧 ⇒ 动作可能太短或没播")
            results[grp] = (None, len(fA), len(fB))
            continue

        # 逐帧比差异率，取**平均**
        n = min(len(fA), len(fB))
        ds = []
        for i in range(n):
            d = diff_ratio(fA[i], fB[i])
            if d is not None:
                ds.append(d)
        avg = sum(ds) / len(ds) if ds else None
        results[grp] = (avg, len(fA), len(fB))
        print(f"  ⇒ 逐帧差异率 {['%.1f%%' % (x*100) for x in ds]}")
        print(f"  ⇒ 平均 {('%.2f%%' % (avg*100)) if avg is not None else '?'}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    for grp, (avg, na, nb) in results.items():
        if avg is None:
            print(f"  {grp:<14} ⚠️ 数据不足（A={na}帧 B={nb}帧）")
            continue
        tag = "✅ 随丝袜状态变化" if avg > 0.005 else "❌ **完全相同（固定播放）**"
        print(f"  {grp:<14} 平均差异 {avg*100:.2f}%  {tag}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())