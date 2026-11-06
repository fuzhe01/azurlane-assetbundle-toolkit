# -*- coding: utf-8 -*-
"""l2d_dress_param_trace.py — 追踪装扮参数（Stock1 等）到底被谁写成中间值（只读）。

现象：Stock1 读到 0.842（既不是 0 也不是 1 的合法档位）。
      装扮参数理论上只应取 0/1（或真源 range 的端点），中间值说明有东西在渐变写它。

候选写者（必须逐个排除）：
  W1 = 我的 firePartStep（会 setParamSmooth 到档位值）
  W2 = 我的 fireReactPos（只写 AngleX/Y/EyeBallX，理论上不碰）
  W3 = 状态机的 stateApply / pins 重放（既有机制）
  W4 = 动作曲线的交叉淡化（motion fade 在动作切换时会把参数从 A 渐变到 B）
  W5 = 物理（physics3 的 Output）

判据：给 setParameterValueById 打桩，记录「谁写的 + 当时栈」，再按参数名过滤。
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
PORT = int(arg("--cdp", "9533"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dresst_{PORT}")


def main():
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

    def ev(expr, timeout=90):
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

    # 打桩 setParameterValueById，只记装扮参数
    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const WATCH=['Stock1','Stock2','ShoseOff','Cloth1','Cloth2','Cloth3'];
      const log=[];
      const orig=core.setParameterValueById.bind(core);
      core.setParameterValueById=function(id,v){
        if(WATCH.includes(id) && log.length<200){
          const st=(new Error()).stack||'';
          // 只留与本项目代码相关的帧
          const frames=String(st).split('\\n').slice(1,5)
            .map(s=>s.trim().replace(/^at\\s+/,'')).filter(Boolean);
          log.push({id:id, v:+Number(v).toFixed(4), frames:frames});
        }
        return orig(id,v);
      };
      await new Promise(res=>setTimeout(res,3000));
      core.setParameterValueById=orig;
      // 汇总：每个参数被写了几次、值域
      const agg={};
      for(const e of log){
        const a=agg[e.id]||(agg[e.id]={n:0,vals:[],frames:{}});
        a.n++; if(a.vals.length<8) a.vals.push(e.v);
        for(const f of e.frames){ a.frames[f]=(a.frames[f]||0)+1; }
      }
      return {total:log.length, agg:agg};
    })()""")
    print("=" * 74)
    print("装扮参数写入追踪（3 秒窗口）")
    print("=" * 74)
    if isinstance(r, dict) and r.get("total"):
        print(f"  总写入 {r['total']} 次")
        for pid, a in (r.get("agg") or {}).items():
            print(f"\n  {pid}: {a['n']} 次，样本值 {a['vals']}")
            top = sorted(a["frames"].items(), key=lambda x: -x[1])[:4]
            for fr, n in top:
                print(f"     {n}x  {fr[:110]}")
    else:
        print("  3 秒内没有任何装扮参数写入 ⇒ 中间值是更早留下的")

    # 当前值 + 该参数的 min/max/default
    r2 = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const WATCH=['Stock1','Stock2','ShoseOff','Cloth1','Cloth2','Cloth3'];
      const o={};
      for(const n of WATCH){
        try{
          const i=core.getParameterIndex(n);
          if(i>=0) o[n]={cur:+core.getParameterValueByIndex(i).toFixed(3),
                         min:core.getParameterMinimumValue(i),
                         max:core.getParameterMaximumValue(i),
                         def:core.getParameterDefaultValue(i)};
        }catch(e){}
      }
      return o;
    })()""")
    print("\n" + "=" * 74)
    print("当前值与值域")
    print("=" * 74)
    print("   ", json.dumps(r2, ensure_ascii=False)[:600])

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
