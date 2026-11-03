# -*- coding: utf-8 -*-
"""l2d_t3_what_blocks.py — 47 个残留参数里，哪些真的造成「遮挡」（只读，CDP）。

上一步（l2d_t3_verify2.py）在 idle9→idle2 后找到 **47 个被保持的非零参数**。
但它们未必都造成「遮挡」——需要逐个验证视觉影响。

判据（每轮重建基线）：
  ① 建立 idle9→idle2 的基线（47 个残留参数都在）
  ② 逐个把残留参数「归位到 idle2 本该有的值」——但 idle2 没有这些参数，
     ∴ 改为「逐个置 0」，看画面**像素**是否变（= 它是否影响渲染）
  ③ 输出「置 0 后画面变化最大」的参数 —— 那些就是真正造成残留视觉的

⚠️ 用像素差异率，不用哈希；先停 ticker。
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

# 从上一步结果取（只挑「开关型」= 值接近 0/1 的，以及大的档位值）
RESIDUAL = ["Param494", "Param91", "Param97", "Param352", "Param483",
            "Param287", "Param532", "Param289", "Param290", "Param291",
            "Param292", "Param125", "Param345", "Param372"]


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
PORT = int(arg("--cdp", "9966"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3blk_{PORT}")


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

    # 建立 idle9 → idle2 的残留基线，并冻结
    print("建立基线：idle9 → idle2，然后冻结")
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle9'); }catch(e){} return true; })()")
    time.sleep(4.0)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle2'); }catch(e){} return true; })()")
    time.sleep(4.0)

    # 冻结
    ev("""(()=>{ try{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const q=(im.motionManager.queueManager._motions)||[];
      const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
      if(e&&e._motion&&!e._motion.__frozen){
        e._motion.__frozen=true;
        e._motion.doUpdateParameters=function(){ return false; };
      }
      a.ticker.stop();
      return true; }catch(e){ return false; } })()""")
    time.sleep(0.5)

    # 记录全部参数（基线）
    base = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const N=c.getParameterCount();
      const v=[]; for(let i=0;i<N;i++) v.push(+c.getParameterValueByIndex(i).toFixed(4));
      const ids=c._parameterIds||[];
      return {N:N, vals:v, ids:ids.map(x=>String(x))};
    })()""")
    if not isinstance(base, dict) or base.get("err"):
        print("  !! 基线失败:", base)
        ws.close()
        return 1
    print(f"  基线参数数 {base['N']}")

    baseImg = shot()
    print(f"  基线截图 len={len(baseImg) if baseImg else 'FAIL'}")

    print("\n" + "=" * 88)
    print("逐个把残留参数置 0，看画面变化")
    print("=" * 88)
    print(f"{'参数':<16}{'原值':>10}{'置0后差异率':>14}")
    print("-" * 88)

    results = []
    for pid in RESIDUAL:
        ix = ev("(()=>{ const c=l2State.app.stage.children[0].internalModel.coreModel;"
                "const i=c.getParameterIndex(%s); return i>=0?i:-1; })()" % json.dumps(pid))
        if not isinstance(ix, int) or ix < 0:
            print(f"  {pid:<16}{'(不存在)':>10}")
            continue
        orig = base["vals"][ix]
        # 置 0 + update + render
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          try{ c.setParameterValueById(%s, 0); }catch(e){}
          try{ const i=c.getParameterIndex(%s);
               if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=0; }catch(e){}
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true;
        })()""" % (json.dumps(pid), json.dumps(pid)))
        time.sleep(0.35)
        img = shot()
        ratio = diff_ratio(baseImg, img) if (baseImg and img) else None
        # 还原
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          try{ c.setParameterValueById(%s, %s); }catch(e){}
          try{ const i=c.getParameterIndex(%s);
               if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=%s; }catch(e){}
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true;
        })()""" % (json.dumps(pid), orig, json.dumps(pid), orig))
        results.append((pid, orig, ratio))
        print(f"  {pid:<16}{orig:>10.3f}"
              f"{'%.2f%%' % (ratio*100) if ratio is not None else '?':>14}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    impacted = [(p, o, r) for p, o, r in results if r is not None and r > 0.002]
    if not impacted:
        print("  ⚠️ 没有任何单个残留参数置 0 能改变画面")
        print("     ⇒ 残留视觉可能由**多个参数组合**造成，或根本不在 G 个参数里")
    else:
        print(f"  ✅ {len(impacted)} 个参数**单独置 0 就能改变画面**（按影响排序）：")
        for p, o, r in sorted(impacted, key=lambda x: -x[2]):
            print(f"     {p:<16} 原值={o:<10.3f} 置0后画面变化 {r*100:.2f}%")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())