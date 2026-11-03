# -*- coding: utf-8 -*-
"""l2d_t3_param352_selfcheck.py — 验证 Param352 的 pin 是否导致 T3（只读，CDP）。

关键怀疑（本轮最重要）：
  `Param352` 是我 2026-11-03 §199 为修**双脚鞋**而**每帧钉住**的参数：
    COSTUME_LINK['ougen_8'].ShoseOff = ['Param352']
    进模型时按主参数档位自动 pin（穿鞋 ⇒ Param352=1）
    costumePins 每帧重申（并写 _savedParameters）
  ⇒ 但 `idle9` 里 Param352 本来就是 1，`idle2` 里**没有曲线**
  ⇒ 我每帧钉 1，等于**阻止 idle2 把它改回**（或阻止任何变化）

  而实测「置 0 后画面变化 **69.54%**」= 它是 T3 最强的影响源。

本脚本：临时关掉 pin，重跑 idle9→idle2，看残留是否消失。
判据：
  A pin 开启（现状）→ idle9→idle2 → 截图 / 参数
  B pin 关闭（清空 pins）→ idle9→idle2 → 截图 / 参数
  若 B 的画面与 idle2 独立画面更接近 ⇒ pin 是残留原因。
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
PORT = int(arg("--cdp", "9977"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3p352_{PORT}")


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

    def seq_and_shot(label):
        """idle9 → idle2 → 冻结 → 截图 + 读参数"""
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle9'); }catch(e){} return true; })()")
        time.sleep(4.0)
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle2'); }catch(e){} return true; })()")
        time.sleep(4.0)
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
        }catch(e){} return true; })()""")
        time.sleep(0.5)
        img = shot()
        st = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const pins=(window.__costumePinsByModel||{})[%s]||{};
          const cg=(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null;
          return {cg:cg, p352:g('Param352'), p372:g('Param372'), p345:g('Param345'),
                  p97:g('Param97'), pins:Object.assign({},pins)};
        })()""" % json.dumps(SHIP))
        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
        print(f"  [{label}] {json.dumps(st, ensure_ascii=False)}")
        return img, st

    # ===== A：pin 开启（现状）=====
    print("=" * 84)
    print("A. pin 开启（现状）")
    print("=" * 84)
    pinsA = ev("""(()=>{
      const pm=(window.__costumePinsByModel||{})[%s];
      return pm?Object.assign({},pm):{};
    })()""" % json.dumps(SHIP))
    print(f"  当前 pins: {json.dumps(pinsA, ensure_ascii=False)}")
    imgA, stA = seq_and_shot("A: pin 开启")

    # ===== B：清空 pins（关掉我的钉值）=====
    print("\n" + "=" * 84)
    print("B. 清空 pins（关掉我加的钉值）")
    print("=" * 84)
    ev("""(()=>{
      const pm=(window.__costumePinsByModel||{})[%s];
      if(pm) for(const k in pm) delete pm[k];
      return true;
    })()""" % json.dumps(SHIP))
    imgB, stB = seq_and_shot("B: pin 清空")

    # ===== C：单独 idle2（不经过 idle9）作为「干净基准」=====
    print("\n" + "=" * 84)
    print("C. 干净基准：直接播 idle（再 idle2，不经过 idle9）")
    print("=" * 84)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(4.0)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle2'); }catch(e){} return true; })()")
    time.sleep(4.0)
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
    }catch(e){} return true; })()""")
    time.sleep(0.5)
    imgC = shot()
    stC = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      return {cg:(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null,
              p352:g('Param352'), p372:g('Param372')};
    })()""")
    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
    print(f"  [C: idle→idle2] {json.dumps(stC, ensure_ascii=False)}")

    print("\n" + "=" * 84)
    print("像素差异率")
    print("=" * 84)
    dAB = diff_ratio(imgA, imgB)
    dAC = diff_ratio(imgA, imgC)
    dBC = diff_ratio(imgB, imgC)
    print(f"  A(pin开) vs B(pin关)     : {'%.2f%%' % (dAB*100) if dAB is not None else '?'}")
    print(f"  A(pin开) vs C(干净基准)  : {'%.2f%%' % (dAC*100) if dAC is not None else '?'}")
    print(f"  B(pin关) vs C(干净基准)  : {'%.2f%%' % (dBC*100) if dBC is not None else '?'}")

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    print(f"  Param352: A={stA.get('p352')} B={stB.get('p352')} C={stC.get('p352')}")
    if dAB is not None and dAB > 0.002:
        print(f"  ⚠️ 关掉 pin 后画面变了（{dAB*100:.2f}%）⇒ **pin 确实影响画面**")
    else:
        print(f"  ✅ 关掉 pin 画面几乎不变（{dAB*100:.2f}% if dAB else '?'）⇒ pin 不是主因")
    if dBC is not None and dAC is not None:
        if dBC < dAC:
            print(f"  ⇒ B(关 pin) 更接近干净基准 C（{dBC*100:.2f}% < {dAC*100:.2f}%）")
            print(f"     **⇒ pin 是 T3 残留的原因之一**")
        else:
            print(f"  ⇒ B 与 C 的距离（{dBC*100:.2f}%）≥ A 与 C（{dAC*100:.2f}%）")
            print(f"     ⇒ pin 不是主因，残留来自别的保持参数")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())