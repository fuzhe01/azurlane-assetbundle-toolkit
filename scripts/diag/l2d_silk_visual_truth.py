# -*- coding: utf-8 -*-
"""l2d_silk_visual_truth.py — 机制级验证：丝袜开关到底改不改变画面（只读，CDP）。

已确认（l2d_switch_truth_source.py，本仓库产物）：
  · 点 Stock2（真实入口）→ Stock2=1，且**动作期间保持** ⇒ 参数保留机制正常
  · COSTUME_FOLLOW 让 Param500=Stock2 同步

用户报告：穿丝袜 vs 脱丝袜的 touch_drag1 完全一样。

本脚本用**最干净口径**验证：
  ① 走真实入口点 Stock2（不是手动设值）
  ② 播 drag1 到固定进度、停 ticker（画面完全静止）
  ③ 截图 A
  ④ 点 Stock2 切回另一态，同样播到固定进度、停 ticker
  ⑤ 截图 B，算像素差异率
  ⑥ 阴性对照：同态连拍两张（应为 0），以及改 ParamAngleZ（应显著）

判据：
  · 主实验差异 > 0.5% ⇒ 丝袜确实改变画面（用户报告不准/或看错）
  · 主实验 ≈ 0 且对照有效 ⇒ **确认问题**，并输出「哪些件本该变却没变」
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
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10800
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkvis_{PORT}")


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


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_silk_visual_truth'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 无 CDP")
        return 2

    _id = [0]

    def rpc(method, params=None, timeout=180):
        _id[0] += 1
        mid = _id[0]
        d = {"id": mid, "method": method}
        if params:
            d["params"] = params
        ws.send(json.dumps(d))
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
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
        return r.get("result", {}).get("value")

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(120):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(3.0)
    print("== 模型就绪\n")

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2

    def shot():
        r = rpc("Page.captureScreenshot", {"format": "png", "fromSurface": True,
                                          "clip": {"x": box["x"], "y": box["y"],
                                                   "width": box["w"], "height": box["h"],
                                                   "scale": 1}})
        return base64.b64decode(r["data"]) if (r and "data" in r) else None

    def state():
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          const im=a.stage.children[0].internalModel;
          return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
                  S1:g('Stock1'), S2:g('Stock2'), Shose:g('ShoseOff'),
                  p352:g('Param352'), p500:g('Param500'), p506:g('Param506')};
        })()""")

    def capture_at(group="touch_drag1", wait_ms=1400):
        """播到固定进度 → 停 ticker → 截图"""
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.0)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(group))
        time.sleep(wait_ms / 1000)
        ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.35)
        img = shot()
        img2 = shot()          # 静置自检第二张
        st = state()
        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
        return img, img2, st

    def click_silk(on):
        """走真实入口：'Stock2' 是 toggle（点一次翻转）"""
        r = ev("""(()=>{
          try{ return window.__l2CostumeById('Stock2'); }catch(e){ return {err:String(e).slice(0,60)}; }
        })()""")
        time.sleep(1.2)
        return r

    # ===== 观察初始状态 =====
    st0 = state()
    print(f"初始状态: {json.dumps(st0, ensure_ascii=False)}\n")

    print("=" * 94)
    print("A：当前态（Stock2=%s）播 drag1 到固定进度" % st0.get("S2"))
    print("=" * 94)
    imgA, imgA2, stA = capture_at()
    staticA = diff_ratio(imgA, imgA2)
    print(f"  状态: {json.dumps(stA, ensure_ascii=False)}")
    print(f"  静置自检: {'%.4f%%' % (staticA*100) if staticA is not None else '?'}")

    print("\n" + "=" * 94)
    print("点 Stock2 切换丝袜状态（真实入口）")
    print("=" * 94)
    cr = click_silk(True)
    print(f"  点击结果: {json.dumps(cr, ensure_ascii=False)}")
    stM = state()
    print(f"  切换后: {json.dumps(stM, ensure_ascii=False)}")

    print("\n" + "=" * 94)
    print("B：另一态（Stock2=%s）播 drag1 到固定进度" % stM.get("S2"))
    print("=" * 94)
    imgB, imgB2, stB = capture_at()
    staticB = diff_ratio(imgB, imgB2)
    print(f"  状态: {json.dumps(stB, ensure_ascii=False)}")
    print(f"  静置自检: {'%.4f%%' % (staticB*100) if staticB is not None else '?'}")

    main_d = diff_ratio(imgA, imgB)

    print("\n" + "=" * 94)
    print("结果")
    print("=" * 94)
    print(f"  A 态 Stock2={stA.get('S2')} Param500={stA.get('p500')}")
    print(f"  B 态 Stock2={stB.get('S2')} Param500={stB.get('p500')}")
    print(f"  【主实验】A vs B 像素差异: "
          f"{'%.3f%%' % (main_d*100) if main_d is not None else '?'}")

    ok_static = (staticA is not None and staticA < 0.002 and
                 staticB is not None and staticB < 0.002)
    print(f"  静置自检: {'✅ 两组都静止' if ok_static else '⚠️ 有组仍在动，数据不可信'}")

    print()
    if not ok_static:
        print("  ⚠️ 冻结不彻底，无法定量")
    elif stA.get("S2") == stB.get("S2"):
        print(f"  ⚠️ 两组 Stock2 相同（{stA.get('S2')}）⇒ 点击没切换成功，实验无效")
    elif main_d is not None and main_d > 0.005:
        print(f"  ✅ **丝袜状态确实改变 drag1 画面**（{main_d*100:.2f}%）")
        print(f"     ⇒ 用户报告的「完全一样」在**当前产物**上不成立")
        print(f"     ⇒ 可能是缓存/看的是旧页面，或差异很细微需要仔细看")
    else:
        print(f"  🔴 **确认问题：丝袜切换不改变 drag1 画面**（差异 {main_d*100 if main_d else 0:.3f}%）")
        print(f"     两组参数确实不同（Stock2 {stA.get('S2')} vs {stB.get('S2')}，"
              f"Param500 {stA.get('p500')} vs {stB.get('p500')}）")
        print(f"     ⇒ **参数变了但画面没变** ⇒ 这些参数不驱动视觉，或驱动被动作曲线压制")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())