# -*- coding: utf-8 -*-
"""gate_time_advance_probe.py — 确认动作时间到底推进了没有（只读，CDP）。

现象：v2 基线所有 ct=0（`_userTimeSeconds - getStartTime()` 恒为 0）
但 group 已切到目标动作 ⇒ 「进了动作组但时间没走」。

可能：
  H1 页面自己的 ticker 没在跑（`l2State.app.ticker.started=false`）
  H2 `_userTimeSeconds` 是 queueManager 内部计数，只在 motion update 时累加，
     而 motion update 只在 ticker 里跑 ⇒ ticker 停了时间就不走
  H3 `window.__l2play` 用的是 `mm.startMotion`，但当前动作被别的东西接管

测法：播动作后**每 200ms 采样一次** `userTime`/`startTime`/`group`/`ticker.started`，
打印时间序列。看时间到底有没有走。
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
import paths as P  # noqa: E402

MODEL = "yilishabai_6"
GROUP = "complete"
PORT = 12700
PROFILE = os.path.join(P.ROOT, ".diag", f"chrome_tadv_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"

SAMPLE = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const mm=im.motionManager;
  const qm=mm.queueManager||null;
  const arr=(qm&&(qm._motions||qm.motions))||[];
  const e=arr[0]||null;
  const ut=(qm&&typeof qm._userTimeSeconds==='number')?qm._userTimeSeconds:null;
  let st=null, et=null;
  if(e){
    try{ st=(typeof e.getStartTime==='function')?e.getStartTime():e._startTimeSeconds; }catch(x){}
    try{ et=(typeof e.getEndTime==='function')?e.getEndTime():e._endTimeSeconds; }catch(x){}
  }
  return {
    tickerStarted: !!(a.ticker&&a.ticker.started),
    group: (mm.state&&mm.state.currentGroup)||null,
    userTime: ut===null?null:+Number(ut).toFixed(3),
    startTime: st===null?null:+Number(st).toFixed(3),
    endTime: et===null?null:+Number(et).toFixed(3),
    progress: (ut!==null&&st!==null)?+Math.max(0,ut-st).toFixed(3):null,
    qLen: arr.length
  };
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_time_advance_probe'):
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
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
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

    st = [0]

    def ev(expr, tmo=200):
        st[0] += 1
        ws.send(json.dumps({"id": st[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": tmo * 1000}}))
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == st[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(120):
        if ev(ready) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 未就绪")
        ws.close()
        return 2
    time.sleep(2.5)

    print("=" * 92)
    print(f"播 {GROUP}，每 200ms 采样")
    print("=" * 92)
    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    print(f"  {'t':>5}{'ticker':>8}{'group':>12}{'userTime':>11}{'start':>10}"
          f"{'end':>10}{'progress':>10}{'qLen':>6}")
    print("  " + "-" * 78)
    prev = None
    for i in range(14):
        time.sleep(0.2)
        s = ev(SAMPLE)
        if not isinstance(s, dict) or s.get("err"):
            print(f"  {i*0.2:>5.1f}s  !! {s}")
            continue
        print(f"  {i*0.2:>5.1f}s{str(s.get('tickerStarted')):>8}{str(s.get('group')):>12}"
              f"{str(s.get('userTime')):>11}{str(s.get('startTime')):>10}"
              f"{str(s.get('endTime')):>10}{str(s.get('progress')):>10}{s.get('qLen'):>6}")
        prev = s

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    last = ev(SAMPLE)
    if isinstance(last, dict):
        if not last.get("tickerStarted"):
            print("  🔴 ticker 没在跑 ⇒ 动作时间不可能推进")
            print("     ⇒ 页面可能在别处 stop 了 ticker（检查是否有残留的 stop）")
        elif last.get("progress") is not None and last.get("progress") > 0:
            print(f"  ✅ 时间在推进（progress={last.get('progress')}s）")
        else:
            print(f"  🔴 ticker 在跑但 progress=0（userTime={last.get('userTime')} "
                  f"start={last.get('startTime')}）")
            print("     ⇒ 说明 queueManager 的时间没累加 ⇒ motion 没被 tick")
            print("     ⇒ 可能页面用自定义 raf 而不是 pixi ticker 驱动 motion")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())