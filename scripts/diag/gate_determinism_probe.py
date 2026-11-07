# -*- coding: utf-8 -*-
"""gate_determinism_probe.py — 查明为什么两次快照不可复现（只读，CDP）。

现象（A4 闸门自检）：
  同一份代码、同一脚本跑两次比对 ⇒ PASS 4 / FAIL 102
  差异都是第 3~4 位小数：Param153 1.1046→1.1044、Param5 1.23→1.2037
  ⇒ 快照**不可复现**，基线不可用

候选原因（逐个验证）：
  H1 动作到达帧不同（固定等待 1.4s，但加载速度波动 ⇒ 停在不同的 _currentTime）
  H2 物理引擎有跨帧累积状态（初始相位不同 ⇒ 稳定后不同）
  H3 呼吸层相位依赖 performance.now()
  H4 eyeBlink 随机（Cubism 有随机眨眼）

判据：读动作的 _currentTime + 物理/呼吸的相位，看两次是否相同；
      若不同 ⇒ H1/H3 成立 ⇒ 必须按**时间戳**冻结而不是按**等待时长**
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

MODEL = "ougen_8"
GROUP = "idle"
PORT = 12300
PROFILE = os.path.join(P.ROOT, ".diag", f"chrome_det_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"


def open_ws(port, profile, url):
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % profile)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.4)
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={port}", "--remote-allow-origins=*",
        f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")):
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    return websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
        except Exception:
            pass
        time.sleep(0.5)
    return None


def ev(ws, state, expr, timeout=200):
    state[0] += 1
    ws.send(json.dumps({"id": state[0], "method": "Runtime.evaluate",
                        "params": {"expression": expr, "awaitPromise": True,
                                   "returnByValue": True, "timeout": timeout * 1000}}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except Exception:
            return {"err": "recv"}
        if m.get("id") == state[0]:
            r = m.get("result", {})
            if "exceptionDetails" in r:
                return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
            return r.get("result", {}).get("value")
    return {"err": "timeout"}


DIAG = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const mm=im.motionManager;
  const out={};
  /* 动作进度 */
  try{
    const q=(mm.queueManager&&mm.queueManager._motions)||[];
    const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
    if(e&&e._motion){
      out.curTime = +Number(e._motion._currentTime||0).toFixed(4);
      out.dur = +Number(e._motion._duration||0).toFixed(4);
      out.frameNo = e._motion._currentFrameNo;
      out.weight = +Number(e._motion._weight||0).toFixed(4);
    }
    out.group = (mm.state&&mm.state.currentGroup)||null;
  }catch(err){ out.errM=''+err; }

  /* 物理相位 */
  try{
    const ph=im.physics;
    if(ph){
      out.physicsPresent=true;
      try{ out.physicsTime = +Number(ph._currentRemainingTime||ph.currentRemainingTime||0).toFixed(4); }catch(e){}
    } else out.physicsPresent=false;
  }catch(e){ out.physicsPresent='err'; }

  /* 参数值（取前几个 + 关键几个） */
  try{
    const g=(p)=>{ try{ return +Number(c.getParameterValueById(p)).toFixed(5); }catch(e){ return null; } };
    out.params = {Param5:g('Param5'), Param6:g('Param6'), Param153:g('Param153'),
                  Stock1:g('Stock1'), ParamAngleX:g('ParamAngleX')};
  }catch(e){ out.params='err'; }

  /* 呼吸层是否在跑 */
  try{ out.breath = !!im.breath; }catch(e){ out.breath='err'; }

  /* performance.now 与页面启动时长 */
  out.now = +(performance.now()/1000).toFixed(3);
  return out;
})()"""


def freeze_and_diag(ws, state, group, wait_ms):
    ev(ws, state, "(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(1.8)
    if group != "idle":
        ev(ws, state,
           "(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(group))
        time.sleep(wait_ms / 1000)
    ev(ws, state, "(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.2)
    ev(ws, state, """(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.15)
    return ev(ws, state, DIAG)


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_determinism_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    results = []
    for run in range(3):
        print(f"\n{'='*80}\n会话 {run+1}/3\n{'='*80}")
        ws = open_ws(PORT + run * 2, PROFILE + f"_{run}", URL)
        if not ws:
            print("  !! 打不开")
            continue
        state = [0]
        ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
                 "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
                 "return !!(m&&m.internalModel);}catch(e){return false}})()")
        for _ in range(120):
            if ev(ws, state, ready) is True:
                break
            time.sleep(0.5)
        else:
            print("  !! 未就绪")
            ws.close()
            continue
        time.sleep(2.5)

        d = freeze_and_diag(ws, state, GROUP, 1400)
        print(f"  {json.dumps(d, ensure_ascii=False)}")
        results.append(d)
        ws.close()

    print("\n" + "=" * 80)
    print("比对各会话的关键量")
    print("=" * 80)
    if len(results) < 2:
        print("  有效会话不足")
        return 2

    KEYS = ["curTime", "dur", "frameNo", "weight", "group", "physicsTime", "breath"]
    print(f"  {'项目':<14}" + "".join(f"{'会话'+str(i+1):>16}" for i in range(len(results))))
    print("  " + "-" * (14 + 16 * len(results)))
    for k in KEYS:
        vals = [r.get(k) if isinstance(r, dict) else None for r in results]
        same = len(set(str(v) for v in vals)) == 1
        print(f"  {k:<14}" + "".join(f"{str(v):>16}" for v in vals)
              + ("  ✅同" if same else "  🔴异"))

    print(f"\n  参数值：")
    for pk in ("Param5", "Param6", "Param153", "Stock1", "ParamAngleX"):
        vals = [(r.get("params") or {}).get(pk) if isinstance(r, dict) else None
                for r in results]
        same = len(set(str(v) for v in vals)) == 1
        print(f"  {pk:<14}" + "".join(f"{str(v):>16}" for v in vals)
              + ("  ✅同" if same else "  🔴异"))

    print("\n" + "=" * 80)
    print("判定")
    print("=" * 80)
    ct = [r.get("curTime") for r in results if isinstance(r, dict)]
    if len(set(str(x) for x in ct)) > 1:
        print(f"  🔴 **动作到达帧不同**（curTime {ct}）")
        print("     ⇒ 固定等待时长不可靠 ⇒ 必须按**目标时间戳**冻结")
        print("     修法：播后用 `_currentTime` 轮询/设置到固定值，再冻结")
    else:
        print(f"  curTime 相同（{ct}）⇒ 到达帧一致")
        print("  ⇒ 差异来自物理/呼吸的跨会话状态（H2/H3）")
        print("     修法：冻结后先跑固定步数让物理收敛，或直接关掉 physics/breath")

    ph = [r.get("physicsTime") for r in results if isinstance(r, dict)]
    if len(set(str(x) for x in ph)) > 1:
        print(f"  🔴 物理相位不同（{ph}）⇒ 物理有跨会话累积状态")
    return 0


if __name__ == "__main__":
    sys.exit(main())