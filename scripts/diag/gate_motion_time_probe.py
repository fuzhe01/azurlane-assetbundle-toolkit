# -*- coding: utf-8 -*-
"""gate_motion_time_probe.py — 枚举 motionManager 的真实字段（只读，CDP）。"""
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
PORT = 12600
PROFILE = os.path.join(P.ROOT, ".diag", f"chrome_mtp_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_motion_time_probe'):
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

    # 播一个动作
    ev("(()=>{ try{ window.__l2play&&window.__l2play('complete'); }catch(e){} return true; })()")
    time.sleep(1.2)

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const mm=im.motionManager;
      const out={mmKeys:[], qKeys:[], entryProto:[], motionProto:[]};

      /* motionManager 自身的字段 */
      out.mmKeys = Object.keys(mm).filter(k=>/time|Time|dur|Dur|frame|Frame/.test(k)).slice(0,20);
      out.mmAll = Object.keys(mm).slice(0,40);

      /* 队列项 */
      const qm=mm.queueManager||null;
      if(qm){ out.qmKeys = Object.keys(qm).slice(0,20);
        const arr=qm._motions||qm.motions||[];
        out.qLen = arr.length;
        if(arr.length){
          const e=arr[0];
          if(e){
            out.qKeys = Object.keys(e).slice(0,25);
            out.entryProto = Object.getOwnPropertyNames(Object.getPrototypeOf(e))
              .filter(k=>/time|Time|dur|weight|finish|start/i.test(k)).slice(0,20);
            try{ out.startTime = typeof e.getStartTime==='function'? e.getStartTime() : e._startTime; }catch(err){}
            try{ out.fadeInStart = typeof e.getFadeInStartTime==='function'? e.getFadeInStartTime():null; }catch(err){}
            try{ out.endTime = typeof e.getEndTime==='function'? e.getEndTime(): e._endTime; }catch(err){}
            const mo=e._motion||e.motion||null;
            if(mo){
              out.motionProto = Object.getOwnPropertyNames(Object.getPrototypeOf(mo))
                .filter(k=>/time|Time|dur|Dur/i.test(k)).slice(0,20);
              try{ out.motionDur = typeof mo.getMotionDuration==='function'?
                +Number(mo.getMotionDuration()).toFixed(3):(mo._motionData? +Number(mo._motionData.duration).toFixed(3):null); }catch(err){}
              out.moKeys = Object.keys(mo).filter(k=>/time|Time|dur|Dur/i.test(k)).slice(0,20);
            }
          }
        }
      }
      /* 直接找 userTimeSeconds 在各种可能的位置 */
      out.userTimeCandidates = {
        '_userTimeSeconds': (typeof mm._userTimeSeconds==='number')?mm._userTimeSeconds:null,
        'userTimeSeconds':  (typeof mm.userTimeSeconds==='number')?mm.userTimeSeconds:null,
      };
      return out;
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !!", r)
        ws.close()
        return 1

    for k in ("mmKeys", "mmAll", "qmKeys", "qLen", "qKeys", "entryProto",
              "startTime", "fadeInStart", "endTime", "motionProto",
              "motionDur", "moKeys", "userTimeCandidates"):
        print(f"  {k:<20} {json.dumps(r.get(k), ensure_ascii=False)[:220]}")

    print("\n" + "=" * 80)
    print("判定")
    print("=" * 80)
    ut = r.get("userTimeCandidates") or {}
    if not any(v is not None for v in ut.values()):
        print("  🔴 motionManager 上没有 userTimeSeconds 字段")
        print("     ⇒ 需从别处取（可能挂在 _motionManager 的父对象 / CubismModel 上）")
    else:
        print(f"  ✅ 找到 userTime 字段: {ut}")
    if r.get("startTime") is not None and any(v is not None for v in ut.values()):
        utv = next(v for v in ut.values() if v is not None)
        print(f"  ⇒ 进度 = {utv} - {r.get('startTime')} = {utv - r.get('startTime'):.3f}")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())