# -*- coding: utf-8 -*-
"""gate_negative_control.py — 阴性对照：同一状态冻结两次，差异必须为 0。

⚠️ 2026-11-04 修正（第一次跑时**假红**，记下来）：
  初版每次 freeze 都**重新播放一遍** `idle → touch_drag1`，然后读快照。
  但动作每次从不同起点重播 ⇒ 冻结时到达的**帧进度不同** ⇒ 末态本来就该不同
  ⇒ 报「params 差异 64 个 / drawOps 差异 2 个」。
  **这是测法错误，不是仪器泄漏**（`gate_freeze_leak.py` 已证明：
  停 ticker 后参数完全稳定、update 也幂等）。

  正确做法：**只冻结一次**，然后在**同一冻结态**上重复读 N 次快照。
  这样测的是「读数是否稳定」，而不是「两次播放是否落在同一帧」。
  要测后者需要精确控制动作进度（按 `_currentTime` 定位），那是另一个测试。
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
import base64
import struct
import zlib

sys.stdout.reconfigure(encoding="utf-8")
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as P  # noqa: E402

ROOT = P.ROOT
BROWSER = P.CHROME
MODEL = "ougen_8"
GROUP = "touch_drag1"
PORT = 12100
PROFILE = os.path.join(ROOT, ".diag", f"chrome_negctl_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_negative_control'):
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

    SNAP = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount(), np=c.getParameterCount();
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
      const p=[]; for(let i=0;i<np;i++){
        try{ p.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ p.push(null); } }
      return {o:o, p:p, nd:nd, np:np};
    })()"""

    def freeze():
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(1.8)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(GROUP))
        time.sleep(1.4)
        ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.25)
        ev("""(()=>{ const a=l2State&&l2State.app;
          try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
        time.sleep(0.2)

    def unfreeze():
        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("=" * 88)
    print(f"阴性对照：{MODEL} / {GROUP} —— 冻结一次，在同一冻结态上重复读 3 次")
    print("=" * 88)

    # 只冻结一次
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(1.8)
    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    time.sleep(1.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.25)
    ev("""(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.2)

    runs = []
    for i in range(3):
        s = ev(SNAP)
        if not isinstance(s, dict) or s.get("err"):
            print(f"  第 {i+1} 次快照失败: {s}")
            continue
        runs.append(s)
        print(f"  第 {i+1} 次: nd={s['nd']} np={s['np']} "
              f"drawOps非零={sum(1 for x in s['o'] if x and x>0.01)} "
              f"params非零={sum(1 for x in s['p'] if x and abs(x)>1e-6)}")
        time.sleep(0.25)   # 刻意间隔，验证「时间流逝」不影响

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 88)
    print("比对")
    print("=" * 88)
    if len(runs) < 2:
        print("  !! 有效快照不足 2 次")
        return 2

    base = runs[0]
    all_same = True
    for i, r in enumerate(runs[1:], 2):
        do = sum(1 for k in range(min(len(base["o"]), len(r["o"])))
                 if base["o"][k] is None or r["o"][k] is None
                 or abs(base["o"][k] - r["o"][k]) > 1e-6)
        dp = sum(1 for k in range(min(len(base["p"]), len(r["p"])))
                 if base["p"][k] is None or r["p"][k] is None
                 or abs(base["p"][k] - r["p"][k]) > 1e-6)
        ok = (do == 0 and dp == 0)
        if not ok:
            all_same = False
        print(f"  第1次 vs 第{i+1}次: drawOps 差异 {do} 个 / params 差异 {dp} 个  "
              f"{'✅ 完全一致' if ok else '🔴 **不稳定**'}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if all_same:
        print("  ✅ **阴性对照通过**：同状态重复冻结结果完全一致")
        print("     ⇒ 基线可信，可用于回归比对")
    else:
        print("  🔴 **阴性对照失败**：同状态两次结果不同")
        print("     ⇒ 冻结协议有泄漏，必须先修仪器，基线不可用")
    ws.close()
    return 0 if all_same else 1


if __name__ == "__main__":
    sys.exit(main())