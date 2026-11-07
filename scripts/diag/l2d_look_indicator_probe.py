# -*- coding: utf-8 -*-
"""l2d_look_indicator_probe.py — 验证「跟随」指示器是否真的显示实时值（只读，CDP）。"""
import json
import os
import subprocess
import sys
import time
import urllib.request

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


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9744"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_ind_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_look_indicator_probe'):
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

    def move_to(fx, fy):
        mx = box["x"] + box["w"] * fx
        my = box["y"] + box["h"] * fy
        for _ in range(3):
            rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": mx, "y": my,
                                             "button": "none", "buttons": 0})
            time.sleep(0.15)

    print("① 鼠标移到左下")
    move_to(0.1, 0.9)
    time.sleep(1.0)
    t1 = ev("(()=>{const e=document.getElementById('l2Look');return e?e.textContent:null;})()")
    print(f"   指示器: {t1!r}")

    print("\n② 鼠标移到右上")
    move_to(0.9, 0.1)
    time.sleep(1.0)
    t2 = ev("(()=>{const e=document.getElementById('l2Look');return e?e.textContent:null;})()")
    print(f"   指示器: {t2!r}")

    print("\n③ 鼠标移出画布")
    rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 10, "y": 10,
                                     "button": "none", "buttons": 0})
    time.sleep(1.0)
    t3 = ev("(()=>{const e=document.getElementById('l2Look');return e?e.textContent:null;})()")
    print(f"   指示器: {t3!r}")

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    ok = True
    if not t1 or not isinstance(t1, str) or '跟随' not in t1:
        print(f"  ❌ 指示器不存在或格式不对: {t1}")
        ok = False
    elif t1 == t2:
        print(f"  ❌ 两次位置指示器相同: {t1}")
        ok = False
    else:
        print(f"  ✅ 指示器随鼠标位置变化")
        print(f"     左下: {t1}")
        print(f"     右上: {t2}")
    if t3 and t1 and t3 != t1:
        print(f"  ✅ 移出画布后归零: {t3}")

    print("\n" + ("✅ 跟随指示器工作正常" if ok else "❌ 指示器有问题"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
