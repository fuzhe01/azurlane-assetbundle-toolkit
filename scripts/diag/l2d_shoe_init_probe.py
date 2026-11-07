# -*- coding: utf-8 -*-
"""l2d_shoe_init_probe.py — 验证进模型时 Param352 是否被自动补到 1（只读，CDP）。"""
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
PORT = int(arg("--cdp", "9788"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_shoeinit_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_shoe_init_probe'):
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

    def ev(expr, timeout=120):
        _id[0] += 1
        ws.send(json.dumps({"id": _id[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": timeout * 1000}}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == _id[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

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
    time.sleep(3.0)   # 等 login/idle 播完、pins 生效
    print(f"== 模型就绪 ({SHIP})，已等 3 秒\n")

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof core[fn]==='function') return +Number(core[fn](i)).toFixed(3);
        }
      }catch(e){} return null; };
      const pins=(window.__costumePinsByModel||{})[%r]||{};
      return {
        shose:+core.getParameterValueById('ShoseOff').toFixed(2),
        p352:+core.getParameterValueById('Param352').toFixed(2),
        op194:OP(194), op195:OP(195), op612:OP(612),
        pins:Object.assign({},pins),
        cg:(im.motionManager&&im.motionManager.state&&im.motionManager.state.currentGroup)||null
      };
    })()""" % SHIP)
    print("当前状态:", json.dumps(r, ensure_ascii=False, indent=1))

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if not isinstance(r, dict) or r.get("err"):
        print("  ❌", r)
        ws.close()
        return 1

    print(f"  ShoseOff={r.get('shose')}  Param352={r.get('p352')}")
    print(f"  op194={r.get('op194')} op195={r.get('op195')} op612={r.get('op612')}")
    print(f"  pins={json.dumps(r.get('pins') or {}, ensure_ascii=False)}")

    ok = True
    if abs((r.get("shose") or 0)) < 0.1:      # 穿鞋档
        if (r.get("p352") or 0) > 0.5:
            print("  ✅ 穿鞋时 Param352 已自动设为 1")
        else:
            print("  ❌ 穿鞋时 Param352 仍为 0 ⇒ 第二只鞋不会出现")
            ok = False
        if (r.get("op612") or 0) > 0.01:
            print("  ✅ 第二只鞋（612）可见")
        else:
            print("  ❌ 第二只鞋（612）不可见")
            ok = False
    else:
        print(f"  （当前是脱鞋档 ShoseOff={r.get('shose')}，两只鞋都该隐藏）")

    print("\n" + ("✅ 双脚鞋初始状态正确" if ok else "❌ 仍有问题"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
