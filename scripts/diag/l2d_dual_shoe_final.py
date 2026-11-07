# -*- coding: utf-8 -*-
"""l2d_dual_shoe_final.py — 验证「穿鞋时两只鞋都可见」（只读，CDP）。

§193 已实测的机制：
  ShoseOff=0（穿鞋）+ Param352=1  → 612 op=1, 194 op=1   ← 两只都在
  ShoseOff=1（脱鞋）+ Param352=1  → 612 op=0, 194 op=0   ← 两只都消失（正确）

所以「只能控制一只脚」的真实场景应该是：**穿鞋时第二只鞋不出现**。
本探针验证：ShoseOff=0 时，Param352 0→1 是否让 612 出现。
"""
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
PORT = int(arg("--cdp", "9777"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dualfin_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_dual_shoe_final'):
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
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof core[fn]==='function') return +Number(core[fn](i)).toFixed(3);
        }
      }catch(e){} return null; };

      const setP=(k,v)=>{ try{ core.setParameterValueById(k,v); }catch(e){}
        try{ const ix=core.getParameterIndex(k);
             if(ix>=0&&core._savedParameters) core._savedParameters[ix]=v; }catch(e){} };

      const out=[];
      const snap=(tag)=>{ core.update();
        out.push({tag:tag, shose:+core.getParameterValueById('ShoseOff').toFixed(2),
                  p352:+core.getParameterValueById('Param352').toFixed(2),
                  op194:OP(194), op195:OP(195), op612:OP(612)}); };

      // 场景1：穿鞋 + Param352=0（当前 idle 默认）
      setP('ShoseOff',0); setP('Param352',0); snap('穿鞋 P352=0');
      // 场景2：穿鞋 + Param352=1
      setP('ShoseOff',0); setP('Param352',1); snap('穿鞋 P352=1');
      // 场景3：脱鞋 + Param352=1
      setP('ShoseOff',1); setP('Param352',1); snap('脱鞋 P352=1');
      // 场景4：脱鞋 + Param352=0
      setP('ShoseOff',1); setP('Param352',0); snap('脱鞋 P352=0');

      return {snaps:out};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 82)
    print("四种组合下三只鞋件的可见性")
    print("=" * 82)
    print(f"{'场景':<20}{'ShoseOff':>10}{'Param352':>10}{'op194':>8}{'op195':>8}{'op612':>8}")
    print("-" * 82)
    for s in r.get("snaps") or []:
        print(f"{s['tag']:<20}{s['shose']:>10}{s['p352']:>10}"
              f"{str(s['op194']):>8}{str(s['op195']):>8}{str(s['op612']):>8}")

    print("\n" + "=" * 82)
    print("判定")
    print("=" * 82)
    snaps = {s["tag"]: s for s in (r.get("snaps") or [])}
    s2 = snaps.get("穿鞋 P352=1") or {}
    if s2.get("op612") and s2["op612"] > 0.01:
        print("  ✅ 穿鞋 + Param352=1 时第二只鞋（612）可见")
        print("     ⇒ 联动配置正确：点 ShoseOff 穿鞋时 Param352 必须为 1")
    else:
        print(f"  ❌ 穿鞋 + Param352=1 时 612 仍不可见（op={s2.get('op612')}）")
        print("     ⇒ 需要再查是否有别的参数控制它")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
