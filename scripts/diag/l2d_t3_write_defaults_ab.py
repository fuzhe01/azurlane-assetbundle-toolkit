# -*- coding: utf-8 -*-
"""l2d_t3_write_defaults_ab.py — 验证「切变体时只清上一变体独有参数」是否有效（只读，CDP）。

背景（T3 最终定性的关键）：
  · 我加的 pin 已移除（`pins={"Param500":0}`，不含 Param352）
  · 但 `idle9 → idle2` 后 `Param352` **仍是 1**（`Param372=-0.92` `Param345=-1.28` 同理）
  · ⇒ 这是 **Cubism 的「保持」语义**：`idle2` 里没有这些曲线，所以它们保持 `idle9` 的值

真正需要的是：**切变体时，把「上一变体有、新变体没有」的参数清回默认值。**
⚠️ 但这与 §134 记载的 `_writeDefaults` 是同一片区域 ——
   「它清掉的正是各待机变体**自己的构图参数**（idle9 定值本来就是 1）」，
   那次被删过一次。

**关键区别**：
  · ❌ 旧做法：清掉「新变体没有曲线的**全部**参数」→ 连新变体自己的构图也清了（错）
  · ✅ 正确做法：只清「**上一变体有曲线、且末值非零**，而**新变体没有曲线**」的参数
    （= 只清「上一变体专有的非零构图」，新变体自己的构图不受影响）

本脚本用 A/B 验证这个判据：
  A 现状（不清）→ idle9→idle2 → 像素
  B 清（按上面的判据）→ idle9→idle2 → 像素
  C 干净基准（idle→idle2）
  判据：B 应显著接近 C。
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
PORT = int(arg("--cdp", "9999"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3wd_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_t3_write_defaults_ab'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    # ===== 预计算：每个动作的参数集合（从 motion3 读，Python 侧）=====
    mdir = os.path.join(ROOT, "Output", "Live2D", SHIP, "motion")

    def curves_of(name):
        f = os.path.join(mdir, name + ".motion3.json")
        if not os.path.isfile(f):
            return None, {}
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        out = {}
        for c in d.get("Curves", []):
            pid = str(c.get("Id") or "").replace("Parameters/", "")
            segs = c.get("Segments") or []
            is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
            last = segs[-1] if segs else None
            out[pid] = {"const": is_const, "last": last}
        return d, out

    _, c9 = curves_of("idle9")
    _, c2 = curves_of("idle2")

    # 判据：idle9 有曲线（且末值非零）、idle2 没有曲线的参数 = 「上一变体专有的非零构图」
    to_clear = []
    for pid, info in c9.items():
        if pid in c2:
            continue
        last = info["last"]
        if last is not None and abs(last) > 0.01:
            to_clear.append(pid)

    print("=" * 88)
    print("判据：idle9 有曲线(末值非零) 且 idle2 没有曲线 ⇒ 需要清除")
    print("=" * 88)
    print(f"  命中 {len(to_clear)} 个参数：{to_clear[:30]}")

    def seq(clear=False):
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
        }catch(e){} return true; })()""")
        time.sleep(0.4)
        if clear:
            ev("""(()=>{
              const a=l2State&&l2State.app;
              const c=a.stage.children[0].internalModel.coreModel;
              const P=%s;
              for(const p of P){
                try{
                  const ix=c.getParameterIndex(p);
                  if(ix<0) continue;
                  const dv=c.getParameterDefaultValue(ix);
                  c.setParameterValueById(p, dv);
                  if(c._savedParameters&&ix<c._savedParameters.length) c._savedParameters[ix]=dv;
                }catch(e){}
              }
              try{ c.update(); }catch(e){}
              return true;
            })()""" % json.dumps(to_clear))
            time.sleep(0.5)
            ev("(()=>{ try{ l2State.app.renderer.render(l2State.app.stage); }catch(e){} return true; })()")
            time.sleep(0.3)
        img = shot()
        st = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          return {p352:g('Param352'), p372:g('Param372'), p345:g('Param345')};
        })()""")
        return img, st

    print("\n" + "=" * 88)
    print("A：不清（现状）")
    print("=" * 88)
    imgA, stA = seq(clear=False)
    print(f"  {json.dumps(stA, ensure_ascii=False)}")

    print("\n" + "=" * 88)
    print("B：按判据清除")
    print("=" * 88)
    imgB, stB = seq(clear=True)
    print(f"  {json.dumps(stB, ensure_ascii=False)}")

    # C：干净基准
    print("\n" + "=" * 88)
    print("C：干净基准（idle → idle2）")
    print("=" * 88)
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
    }catch(e){} return true; })()""")
    time.sleep(0.4)
    imgC = shot()

    print("\n" + "=" * 88)
    print("像素差异率")
    print("=" * 88)
    dAB = diff_ratio(imgA, imgB)
    dAC = diff_ratio(imgA, imgC)
    dBC = diff_ratio(imgB, imgC)
    print(f"  A(不清) vs B(清除)   : {'%.2f%%' % (dAB*100) if dAB is not None else '?'}")
    print(f"  A(不清) vs C(干净)   : {'%.2f%%' % (dAC*100) if dAC is not None else '?'}")
    print(f"  B(清除) vs C(干净)   : {'%.2f%%' % (dBC*100) if dBC is not None else '?'}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if dBC is not None and dAC is not None:
        if dBC < dAC * 0.5:
            print(f"  ✅ 清除后显著接近干净基准（{dBC*100:.2f}% vs {dAC*100:.2f}%）")
            print(f"     ⇒ **「只清上一变体专有的非零构图参数」这个判据有效**")
            print(f"     ⇒ 可以作为 T3 的修法（且不会像旧 _writeDefaults 那样清掉自己的构图）")
        else:
            print(f"  ⚠️ 清除后仍未接近基准（{dBC*100:.2f}% vs {dAC*100:.2f}%）")
            print(f"     ⇒ 判据不够，或还有别的残留源")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())