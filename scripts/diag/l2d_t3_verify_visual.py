# -*- coding: utf-8 -*-
"""l2d_t3_verify_visual.py — 像素级验证「T3 遮挡」现象是否真实存在（只读，CDP）。

前一步结论：
  · idle vs idle9 差异：opacity 13 件 / 顶点位移 122 件（占比 14%）
  · 位移最大的是腿部/脚部（Part142/158/161/163/164），幅度仅 1.5~2.4
  · opacity 变化主要是「互动按钮」（Part98 进入菜单ui / Part239 常规点头 / …）

⇒ **不是「整幅画面推近」**，所以「臀部特写件」这个定性可能也需要修正。

本脚本直接验证用户描述的现象：
  ① 播 idle9 → 截图（基准 = 有特写）
  ② 切 idle2（缺 P91/P97 曲线的待机）→ 截图
  ③ 两者**像素差异率**
  ④ 关键：idle2 的自己画面对不对？与 idle 比差异多少？

判据：若 idle2 的画面与 idle9 高度相似（而非与 idle 相似），说明确实「保持了 idle9 的构图」。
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
PORT = int(arg("--cdp", "9944"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3v_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_t3_verify_visual'):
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

    def play_and_shot(name, wait=3500, freeze=True):
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(name))
        time.sleep(wait / 1000)
        if freeze:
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
        return shot()

    print("=" * 88)
    print("逐个待机截图（冻结后）")
    print("=" * 88)
    shots = {}
    for name in ["idle", "idle9", "idle2", "idle3", "idle4", "idle5", "idle6", "idle7"]:
        shots[name] = play_and_shot(name)
        print(f"  {name:<8} 截图完成 len={len(shots[name]) if shots[name] else 'FAIL'}")

    # 关键：从 idle9 直接切到 idle2（模拟用户描述「播完 idle9 后播别的待机」）
    print("\n" + "=" * 88)
    print("关键路径：idle9 → idle2（不经过 idle）")
    print("=" * 88)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle9'); }catch(e){} return true; })()")
    time.sleep(3.5)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle2'); }catch(e){} return true; })()")
    time.sleep(3.5)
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
    shots["idle9→idle2"] = shot()

    print("\n" + "=" * 88)
    print("像素差异率矩阵")
    print("=" * 88)
    keys = ["idle", "idle9", "idle2", "idle3", "idle9→idle2"]
    print(f"{'':<14}" + "".join(f"{k:>14}" for k in keys))
    for a in keys:
        row = f"{a:<14}"
        for b in keys:
            if a == b:
                row += f"{'—':>14}"
            else:
                r = diff_ratio(shots.get(a), shots.get(b))
                row += f"{'%.1f%%' % (r*100) if r is not None else '?':>14}"
        print(row)

    print("\n" + "=" * 88)
    print("判定（T3：idle9 → idle2 是否残留 idle9 构图）")
    print("=" * 88)
    d_9_to_2 = diff_ratio(shots.get("idle9"), shots.get("idle9→idle2"))
    d_idle_to_2 = diff_ratio(shots.get("idle"), shots.get("idle9→idle2"))
    d_idle_to_9 = diff_ratio(shots.get("idle"), shots.get("idle9"))

    print(f"  idle9  vs  (idle9→idle2)  : {'%.2f%%' % (d_9_to_2*100) if d_9_to_2 is not None else '?'}")
    print(f"  idle   vs  (idle9→idle2)  : {'%.2f%%' % (d_idle_to_2*100) if d_idle_to_2 is not None else '?'}")
    print(f"  idle   vs  idle9          : {'%.2f%%' % (d_idle_to_9*100) if d_idle_to_9 is not None else '?'}")

    if d_9_to_2 is not None and d_idle_to_2 is not None:
        if d_9_to_2 < d_idle_to_2:
            print("\n  ⚠️ **idle9→idle2 的画面更接近 idle9 而不是 idle**")
            print("     ⇒ 确认 T3：切到 idle2 时残留了 idle9 的构图")
        else:
            print("\n  ✅ idle9→idle2 的画面更接近 idle")
            print("     ⇒ **T3 未复现**（可能是别的前置条件，或已修复）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())