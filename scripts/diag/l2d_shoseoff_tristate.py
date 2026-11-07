# -*- coding: utf-8 -*-
"""l2d_shoseoff_tristate.py — 验证 ShoseOff 三态各驱动哪些 drawable（只读，CDP）。

已知：ShoseOff 从 -1 扫到 1 时，drawable 194/195/612 同时移动（= 两只鞋联动）。
       所以**不需要**额外参数，ShoseOff 自己就是双脚开关。

用户报「只能控制一只脚」⇒ 怀疑是**前端把三态压成两态**：
  PROJECT_STATUS 记载前端做过 `_offV = _midV`（关端取默认档），
  即把 -1 这一档**排除**掉了。若 -1 才是「两只都脱」的档，那排除它就等于丢了一半行为。

本脚本实测三档各自让哪些 drawable 变化、以及可见性（opacity）如何，
判据落在**渲染有效值**（顶点 + opacity），不看参数回读。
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
PORT = int(arg("--cdp", "9600"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_shoe3_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_shoseoff_tristate'):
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

    def ev(expr, timeout=180):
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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const pid='ShoseOff';
      const ix=core.getParameterIndex(pid);
      if(ix<0) return {err:'无 ShoseOff'};
      const lo=core.getParameterMinimumValue(ix),
            hi=core.getParameterMaximumValue(ix),
            df=core.getParameterDefaultValue(ix);

      const WATCH=[194,195,612,183,184,615,616,618,757,828];
      const state=(v)=>{
        core.setParameterValueById(pid, v);
        core.update();
        const o={};
        for(const i of WATCH){
          try{
            const op=core.getDrawableOpacityByIndex?core.getDrawableOpacityByIndex(i):null;
            const vp=core.getDrawableVertexPositions(i);
            o[i]={op:(op===null?null:+op.toFixed(3)),
                  x:(vp&&vp.length?+vp[0].toFixed(2):null),
                  y:(vp&&vp.length?+vp[1].toFixed(2):null)};
          }catch(e){ o[i]=null; }
        }
        return o;
      };

      const A=state(lo), B=state(df), C=state(hi);
      // 还原
      try{ core.setParameterValueById(pid, df); core.update(); }catch(e){}
      return {lo:lo, def:df, hi:hi, atLo:A, atDef:B, atHi:C};
    })()""")
    print("ShoseOff 三档实测:", json.dumps({k: v for k, v in (r or {}).items()
                                            if k in ("lo", "def", "hi")}, ensure_ascii=False))
    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    for tag, key in (("最低档 (-1)", "atLo"), ("默认档 (0)", "atDef"), ("最高档 (1)", "atHi")):
        print(f"\n{tag}:")
        d = r.get(key) or {}
        for i, v in d.items():
            if v is None:
                print(f"  drawable {i}: 无数据")
                continue
            print(f"  drawable {i:<5} opacity={v.get('op')}  顶点=({v.get('x')}, {v.get('y')})")

    print("\n" + "=" * 78)
    print("判定")
    print("=" * 78)
    a, b, c = r.get("atLo") or {}, r.get("atDef") or {}, r.get("atHi") or {}
    for i in ("194", "195", "612"):
        va, vb, vc = a.get(i), b.get(i), c.get(i)
        if not (va and vb and vc):
            continue
        print(f"  drawable {i}: op {va.get('op')} / {vb.get('op')} / {vc.get('op')}"
              f"   (min/default/max)")
    print("\n  ⇒ 若三档的 opacity 各不相同，说明这是**三态**参数，")
    print("     前端把它压成两态（_offV=_midV）就会丢掉一档行为 —— 这正是「只能控制一只脚」。")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
