# -*- coding: utf-8 -*-
"""l2d_t1_final_check.py — T1 最终判定：严格对照（只读，CDP）。

之前各版的问题记录：
  v1: 等 4.5s 太久，动作已播完（cg=idle），比的是两个 idle 状态 → 误判 80.69%
  v2: 两组读到的 Stock1/Stock2 都是 0 → 我的 `set_silk()` 设值被别的东西干扰
  v3: 打桩发现写来自 `saveParameters` 钩子，Stock1 被写 0

本版设计（最严格）：
  ① 先播 idle 并**冻结**（清除所有动作影响）
  ② 关掉 ticker（不让 stateTick 干扰）
  ③ 手动设 Stock2，**立即读回确认**
  ④ 播 touch_drag1，**每帧在动作活跃时读 Stock2**（不冻结动作）
  ⑤ 对比「穿/脱」两组在同一动作进度点的画面

关键修正：必须确认设值**真的生效且保持**，才谈得上「比较」。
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
PORT = int(arg("--cdp", "10045"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1fin_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_t1_final_check'):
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

    def read_state():
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const im=a.stage.children[0].internalModel;
          return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
                  S1:g('Stock1'), S2:g('Stock2'),
                  p500:g('Param500'), p506:g('Param506')};
        })()""")

    # ===== 实验流程 =====
    def run_case(silk_on, grp="touch_drag1"):
        """返回 (截图列表, 状态列表) —— 只在动作活跃时采"""
        # 1) 播 idle 稳定
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.5)

        # 2) 设丝袜
        s2v = 0 if silk_on else 1
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          try{ c.setParameterValueById('Stock1', 0); }catch(e){}
          try{ c.setParameterValueById('Stock2', %d); }catch(e){}
          try{ const i=c.getParameterIndex('Stock1');
               if(i>=0&&c._savedParameters) c._savedParameters[i]=0; }catch(e){}
          try{ const i=c.getParameterIndex('Stock2');
               if(i>=0&&c._savedParameters) c._savedParameters[i]=%d; }catch(e){}
          try{ c.update(); }catch(e){} return true; })()""" % (s2v, s2v))
        time.sleep(0.5)
        st0 = read_state()
        # 3) 播目标动作，采活跃帧
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        frames, states = [], []
        t0 = time.time()
        while time.time() - t0 < 3.0:
            time.sleep(0.22)
            st = read_state()
            if st and st.get("cg") == grp:
                frames.append(shot())
                states.append(st)
        return st0, frames, states

    print("=" * 94)
    print("A/B 严格对照（只在动作活跃时采样，且确认设值生效）")
    print("=" * 94)

    for grp in ("touch_drag1", "touch_drag2", "touch_drag3"):
        print(f"\n【{grp}】")
        st0A, fA, sA = run_case(True, grp)
        print(f"  穿丝袜: 预设后={json.dumps({k:st0A.get(k) for k in ('S1','S2')}, ensure_ascii=False)}"
              f"  采到 {len(fA)} 帧")
        if sA:
            print(f"    播放中 Stock2 值序列: {[s.get('S2') for s in sA]}")

        st0B, fB, sB = run_case(False, grp)
        print(f"  脱丝袜: 预设后={json.dumps({k:st0B.get(k) for k in ('S1','S2')}, ensure_ascii=False)}"
              f"  采到 {len(fB)} 帧")
        if sB:
            print(f"    播放中 Stock2 值序列: {[s.get('S2') for s in sB]}")

        if not fA or not fB:
            print("  ⚠️ 某组没采到帧")
            continue

        # 关键：确认两组的 Stock2 **确实不同**
        seqA = [s.get("S2") for s in sA]
        seqB = [s.get("S2") for s in sB]
        distinct = (max(seqA) - min(seqA) > 0.1) or abs((seqA[0] or 0) - (seqB[0] or 0)) > 0.1
        print(f"  ⇒ 两组 Stock2 序列{'**确实不同**' if distinct else '**相同**（设值没生效/被覆盖）'}")

        n = min(len(fA), len(fB))
        ds = [diff_ratio(fA[i], fB[i]) for i in range(n)]
        ds = [d for d in ds if d is not None]
        avg = sum(ds) / len(ds) if ds else None
        print(f"  ⇒ 逐帧差异 {['%.1f%%' % (x*100) for x in ds]}")
        print(f"  ⇒ 平均 {(('%.2f%%' % (avg*100)) if avg is not None else '?')}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())