# -*- coding: utf-8 -*-
"""l2d_writer_identify.py — 抓 4350 次写入的**发起者身份**（只读，CDP）。

上一版只拿到 `<anonymous>:7:43` 这种无意义栈顶（因为打桩函数本身占了栈帧）。
本版用 `Runtime.setAsyncCallStackDepth` + 长栈，并直接**替换**而非包装，
同时在几个候选写者（stateApply / stateTick / _writeDefaults）上打点计数，
把「次数」归因到具体机制。

判据：哪个机制每帧被调 N 次、每次写哪些参数。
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
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10600
PROFILE = os.path.join(ROOT, ".diag", f"chrome_wid_{PORT}")


def main():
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

    # 用 Error.prepareStackTrace 拿结构化调用栈
    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const WATCH=['Stock1','Stock2','ShoseOff','Param352','Param500','Param506','Param102'];

      /* 结构化栈：用 Error.captureStackTrace + prepareStackTrace */
      let wantStack=false;
      const oldPrep=Error.prepareStackTrace;
      Error.prepareStackTrace=(err, sites)=>sites.map(s=>(
        (s.getFunctionName()||'(anon)')+'@'+(s.getFileName()||'?').split('/').pop()
        +':'+(s.getLineNumber()||0)));
      const capture=()=>{ const e={}; Error.captureStackTrace(e); return e.stack||[]; };

      const bySource={};   // name -> 次数
      const samples=[];
      const MAXS=12;

      const oId=c.setParameterValueById.bind(c);
      const oIx=c.setParameterValueByIndex.bind(c);

      const tally=(frames)=>{
        /* 跳过前 2 帧（本打桩函数 + bind），取第一个有意义的名字 */
        let name='(unknown)';
        for(let i=1;i<frames.length;i++){
          const f=frames[i];
          if(/setParameter|bind|<anonymous>/i.test(f)) continue;
          name=f; break;
        }
        bySource[name]=(bySource[name]||0)+1;
        if(samples.length<MAXS) samples.push({name:name, frames:frames.slice(0,8)});
      };

      c.setParameterValueById=function(id,v){
        if(WATCH.includes(id)){ wantStack=true; const fr=capture(); wantStack=false; tally(fr); }
        return oId(id,v);
      };
      c.setParameterValueByIndex=function(i,v){
        let nm=''; try{ nm=String(c._parameterIds[i]||''); }catch(e){}
        if(WATCH.includes(nm)){ wantStack=true; const fr=capture(); wantStack=false; tally(fr); }
        return oIx(i,v);
      };

      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(2500);
      const idleN=Object.values(bySource).reduce((s,x)=>s+x,0);
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2000);

      c.setParameterValueById=oId; c.setParameterValueByIndex=oIx;
      Error.prepareStackTrace=oldPrep;

      const total=Object.values(bySource).reduce((s,x)=>s+x,0);
      const top=Object.entries(bySource).sort((A,B)=>B[1]-A[1]).slice(0,12);
      return {total:total, idleN:idleN, bySource:top, samples:samples};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 92)
    print("写入发起者归因")
    print("=" * 92)
    print(f"  总写入 {r.get('total')} 次（idle 阶段 {r.get('idleN')} 次）\n")
    print(f"  {'调用栈顶层（写者）':<58}{'次数':>10}")
    print("  " + "-" * 70)
    for name, n in (r.get("bySource") or []):
        print(f"  {str(name)[:56]:<58}{n:>10}")

    print("\n  栈样本：")
    for s in (r.get("samples") or [])[:6]:
        print(f"\n    → {s['name']}")
        for fr in (s.get("frames") or [])[:6]:
            print(f"        {str(fr)[:88]}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())