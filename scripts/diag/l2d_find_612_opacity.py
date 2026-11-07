# -*- coding: utf-8 -*-
"""l2d_find_612_opacity.py — 找出控制 drawable 612 不透明度的参数（只读，CDP）。

已知（§192 + l2d_shoe612_offscreen）：
  · ShoseOff 从 -1 扫到 1 时，612 的**顶点**会动（参数确实驱动它）
  · 但 612 的 **opacity 恒为 0** ⇒ 看不见 ⇒ 用户报「只能控制一只脚」

本脚本：遍历该模型全部 582 个参数，逐个扫 min/max，找出**能让 612 的 opacity 变正**的那个。
判据落在渲染有效值（opacity），不看参数名、不猜。

用法: py -3 scripts/diag/l2d_find_612_opacity.py --port 8777 --ship ougen_8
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
TARGET = int(arg("--target", "612"))
PORT = int(arg("--cdp", "9622"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_find612_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_find_612_opacity'):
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

    def ev(expr, timeout=300):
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
    print(f"== 模型就绪 ({SHIP})，目标 drawable {TARGET}\n")

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;
      if(!core) return {err:'no core'};
      const T=%d;

      const opOf=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return +Number(core[fn](i)).toFixed(4);
          }
          if(core._model&&core._model.drawables&&core._model.drawables.opacities)
            return +Number(core._model.drawables.opacities[i]).toFixed(4);
        }catch(e){}
        return null;
      };

      const base=opOf(T);
      const hits=[];
      const n=core.getParameterCount();
      const ids=core._parameterIds||[];
      for(let i=0;i<n;i++){
        const pid=ids[i]||('Param'+i);
        let lo,hi,def,saved;
        try{
          lo=core.getParameterMinimumValue(i); hi=core.getParameterMaximumValue(i);
          def=core.getParameterDefaultValue(i); saved=core.getParameterValueByIndex(i);
        }catch(e){ continue; }
        if(!(hi>lo)) continue;
        let best=base;
        // 扫 lo 与 hi 两个端点（不必扫中间：opacity 通常是阶梯/线性，端点必现极值）
        for(const v of [lo,hi]){
          try{ core.setParameterValueById(pid,v); core.update(); }catch(e){ continue; }
          const o=opOf(T);
          if(o!==null && (best===null || Math.abs(o-base)>Math.abs(best-base))) best=o;
        }
        try{ core.setParameterValueById(pid,saved); core.update(); }catch(e){}
        if(best!==null && base!==null && Math.abs(best-base)>0.01){
          hits.push({pid:pid, base:base, at:best, delta:+(best-base).toFixed(4)});
        }
      }
      return {target:T, baseOpacity:base, paramCount:n, hits:hits};
    })()""" % TARGET)

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print(f"  基线 opacity = {r.get('baseOpacity')}   扫了 {r.get('paramCount')} 个参数")
    hits = r.get("hits") or []
    print(f"\n能改变 opacity 的参数: {len(hits)} 个")
    for h in sorted(hits, key=lambda x: -abs(x.get("delta", 0)))[:20]:
        print(f"  {h['pid']:<22} {h['base']} → {h['at']}  (Δ{h['delta']})")

    print("\n" + "=" * 78)
    print("判定")
    print("=" * 78)
    if not hits:
        print(f"  ⚠️ 没有任何单个参数能把 {TARGET} 的 opacity 变正")
        print("     ⇒ 它可能被**部件级 opacity**（Part）或**遮罩**控制，不是参数")
        print("     下一步：扫 Part opacity（core.setPartOpacityByIndex）")
    else:
        print(f"  ✅ 找到 {len(hits)} 个候选，最可能的在上表（按 |Δ| 排序）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
