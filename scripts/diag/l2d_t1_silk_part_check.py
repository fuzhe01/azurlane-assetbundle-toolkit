# -*- coding: utf-8 -*-
"""l2d_t1_silk_part_check.py — 确认差异是否落在「丝袜件」上（只读，CDP）。

上一步结论：touch_drag1/2/3 在穿/脱丝袜时的画面差异 9.47% / 6.88% / 23.72%
⇒ 丝袜状态**确实影响画面**，不是固定播放。

但需要确认：这 9% 差异是「丝袜件本身的显隐」还是「别的部分被顺手带动」？

判据（三层）：
  ① 丝袜件 opacity：d733(全丝袜) / d569(全光腿) / d562(丝袜大腿)
  ② 关键：穿/脱两组的这些件是否**不同**
  ③ 若件状态相同但画面有差异 ⇒ 差异来自别处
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
PORT = int(arg("--cdp", "10056"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t1sp_{PORT}")

# 丝袜相关的 drawable（§200 已确认）
WATCH_D = [733, 569, 562, 591, 734, 735, 196, 361, 461, 604, 609]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_t1_silk_part_check'):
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

    def read_silk():
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const OP=(i)=>{ try{
            for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
              if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(2);
            }}catch(e){} return null; };
          const D=%s; const o={};
          for(const i of D) o['d'+i]=OP(i);
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const im=a.stage.children[0].internalModel;
          return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
                  S1:g('Stock1'), S2:g('Stock2'), p500:g('Param500'),
                  ops:o};
        })()""" % json.dumps(WATCH_D))

    def run_case(silk_on, grp):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.5)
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
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        states = []
        t0 = time.time()
        while time.time() - t0 < 2.6:
            time.sleep(0.22)
            st = read_silk()
            if st and st.get("cg") == grp:
                states.append(st)
        return states

    grp = "touch_drag1"
    print("=" * 92)
    print(f"丝袜件状态对比（{grp} 播放中）")
    print("=" * 92)

    sA = run_case(True, grp)
    sB = run_case(False, grp)

    print(f"\n  穿丝袜（S2=0）采到 {len(sA)} 帧")
    if sA:
        print(f"    参数: S1={sA[0].get('S1')} S2={sA[0].get('S2')} p500={sA[0].get('p500')}")
        print(f"    件:   {json.dumps(sA[0].get('ops'), ensure_ascii=False)}")

    print(f"\n  脱丝袜（S2=1）采到 {len(sB)} 帧")
    if sB:
        print(f"    参数: S1={sB[0].get('S1')} S2={sB[0].get('S2')} p500={sB[0].get('p500')}")
        print(f"    件:   {json.dumps(sB[0].get('ops'), ensure_ascii=False)}")

    print("\n" + "=" * 92)
    print("逐件对比")
    print("=" * 92)
    if sA and sB:
        oA, oB = sA[0].get("ops") or {}, sB[0].get("ops") or {}
        diff_keys = []
        for k in oA:
            va, vb = oA.get(k), oB.get(k)
            if va is None or vb is None:
                continue
            if abs(va - vb) > 0.05:
                diff_keys.append((k, va, vb))
        if diff_keys:
            print(f"  **有差异的件 {len(diff_keys)} 个**：")
            for k, va, vb in diff_keys:
                print(f"    {k:<10} 穿={va}  脱={vb}   ← **这就是丝袜差异的载体**")
        else:
            print(f"  ⚠️ 所有监视的件状态相同 ⇒ 画面差异来自别处")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    if sA and sB and (sA[0].get("S2") != sB[0].get("S2")):
        print(f"  ✅ Stock2 两组确实不同（{sA[0].get('S2')} vs {sB[0].get('S2')}）")
    if diff_keys:
        print(f"  ✅ **丝袜件确实随状态变化** ⇒ 三个动作不是「固定播放」")
        print(f"     ⇒ 用户描述的现象在**当前版本已不复现**（§200/§201 的修复可能已解决）")
    else:
        print(f"  ⚠️ 丝袜件状态相同 —— 需进一步查画面差异来自哪里")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())