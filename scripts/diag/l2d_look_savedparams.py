# -*- coding: utf-8 -*-
"""l2d_look_savedparams.py — 验证「必须同时更新 _savedParameters」（只读，CDP）。

PROJECT_STATUS §2.5 记载（2026-11-02 待机切换残留修复）：
  「**必须同时更新 `_savedParameters`（存档值）**：实测对目标参数 `nWrites = 0`
   但值仍是 1 —— 没有任何代码写它，是 vendor 的 `loadParameters()` 每帧从存档值复原。
   只写当前值不改存档 = 白写。」

本轮三层跟随很可能踩的是同一个坑：
  LOW ticker 里 `setParameterValueById(ParamAngleX, 24)` 写了当前值，
  但 `loadParameters()` 在帧末从 `_savedParameters` 复原 ⇒ 画面不变。

判据：
  A 只写当前值 → 读回被复原成 0
  B 同时写当前值 + 存档值 → 读回保持

用法: py -3 scripts/diag/l2d_look_savedparams.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9677"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_savedp_{PORT}")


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
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;
      if(!core) return {err:'no core'};

      // 找出存档值的存放位置
      const probes={};
      probes.hasSavedParams = !!core._savedParameters;
      probes.savedLen = core._savedParameters?core._savedParameters.length:-1;
      probes.paramCount = core.getParameterCount();

      const PID='ParamAngleX';
      const ix=core.getParameterIndex(PID);
      if(ix<0) return {err:'无 '+PID};
      probes.index=ix;

      // 读当前值 + 存档值
      const readCur=()=>+core.getParameterValueByIndex(ix).toFixed(3);
      const readSaved=()=>{
        try{ return core._savedParameters?+Number(core._savedParameters[ix]).toFixed(3):null; }
        catch(e){ return null; }
      };

      probes.before={cur:readCur(), saved:readSaved()};

      // A：只写当前值，等几帧看是否被复原
      core.setParameterValueById(PID, 30);
      probes.afterSet_cur=readCur();
      await new Promise(r=>setTimeout(r,400));
      probes.afterWait_A={cur:readCur(), saved:readSaved()};

      // B：同时写当前值 + 存档值
      core.setParameterValueById(PID, 30);
      try{ if(core._savedParameters) core._savedParameters[ix]=30; }catch(e){}
      probes.afterSet_B={cur:readCur(), saved:readSaved()};
      await new Promise(r=>setTimeout(r,400));
      probes.afterWait_B={cur:readCur(), saved:readSaved()};

      // 还原
      try{ core.setParameterValueById(PID,0); if(core._savedParameters) core._savedParameters[ix]=0; }catch(e){}
      return probes;
    })()""")
    print(json.dumps(r, ensure_ascii=False, indent=1)[:900])

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if not isinstance(r, dict) or r.get("err"):
        print("  ❌", r)
        ws.close()
        return 1
    a_ = r.get("afterWait_A") or {}
    b_ = r.get("afterWait_B") or {}
    print(f"  A 只写当前值 → 等待后: cur={a_.get('cur')} saved={a_.get('saved')}")
    print(f"  B 同时写存档 → 等待后: cur={b_.get('cur')} saved={b_.get('saved')}")
    if a_.get("cur") is not None and abs(a_.get("cur", 0)) < 0.1:
        print("  ✅ 复现：只写当前值会被 loadParameters 复原成 0")
    if b_.get("cur") is not None and abs(b_.get("cur", 0) - 30) < 0.1:
        print("  ✅ 修法有效：同时写存档值后能保持")
    elif b_.get("cur") is not None:
        print(f"  ⚠️ 同时写存档后仍是 {b_.get('cur')}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
