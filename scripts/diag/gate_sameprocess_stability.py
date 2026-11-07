# -*- coding: utf-8 -*-
"""gate_sameprocess_stability.py — 同一进程内连续测同一动作组 N 次（只读，CDP）。

目的：把「不稳定」拆成两种情况：
  A 同进程内不稳定 ⇒ 冻结协议本身有泄漏（物理/动作仍在推进）
  B 同进程稳定但跨进程不稳 ⇒ 环境差异（加载顺序/资源时序）

必测项：
  ① 同进程连续 5 次 freeze → snapshot → unfreeze 的 drawOps 差异
  ② 每次记录 _currentTime / group，确认到达同一帧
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

MODEL = "yilishabai_6"       # 差异最大的模型
GROUP = "touch_special"
PORT = 12500
PROFILE = os.path.join(P.ROOT, ".diag", f"chrome_sps_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"

SNAP = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
    }}catch(e){} return null; };
  const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
  let curTime=null, grp=null;
  try{
    const mm=im.motionManager;
    const q=(mm.queueManager&&mm.queueManager._motions)||[];
    const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
    if(e&&e._motion) curTime=+Number(e._motion._currentTime||0).toFixed(4);
    grp=(mm.state&&mm.state.currentGroup)||null;
  }catch(err){}
  return {o:o, curTime:curTime, grp:grp, nd:nd};
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_sameprocess_stability'):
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

    def ev(expr, tmo=300):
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
    print(f"== {MODEL} 就绪，测 {GROUP} 同进程 5 次 ==\n")

    runs = []
    for i in range(5):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(1.8)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(GROUP))
        time.sleep(1.4)
        ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.15)
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          try{ if(im.breath&&!im.breath.__off){ im.breath.__off=im.breath.updateParameters;
            im.breath.updateParameters=function(){}; } }catch(e){}
          try{ if(im.eyeBlink&&!im.eyeBlink.__off){ im.eyeBlink.__off=im.eyeBlink.updateParameters;
            im.eyeBlink.updateParameters=function(){}; } }catch(e){}
          try{ if(im.focusController&&!im.focusController.__off){
            im.focusController.__off=im.focusController.update;
            im.focusController.update=function(){}; } }catch(e){}
          try{ if(im.physics&&!im.physics.__off){ im.physics.__off=im.physics.evaluate;
            im.physics.evaluate=function(){}; } }catch(e){}
          return true;
        })()""")
        time.sleep(0.12)
        ev("""(()=>{ const a=l2State&&l2State.app;
          try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
        time.sleep(0.12)
        s = ev(SNAP)
        runs.append(s)
        print(f"  第{i+1}次: curTime={s.get('curTime')} grp={s.get('grp')} "
              f"ops非零={sum(1 for x in (s.get('o') or []) if x and x>0.01)}")
        # 恢复
        ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          try{ if(im.breath&&im.breath.__off){ im.breath.updateParameters=im.breath.__off;
            delete im.breath.__off; } }catch(e){}
          try{ if(im.eyeBlink&&im.eyeBlink.__off){ im.eyeBlink.updateParameters=im.eyeBlink.__off;
            delete im.eyeBlink.__off; } }catch(e){}
          try{ if(im.focusController&&im.focusController.__off){
            im.focusController.update=im.focusController.__off;
            delete im.focusController.__off; } }catch(e){}
          try{ if(im.physics&&im.physics.__off){ im.physics.evaluate=im.physics.__off;
            delete im.physics.__off; } }catch(e){}
          try{ l2State.app.ticker.start(); }catch(e){} return true;
        })()""")
        time.sleep(0.3)

    print("\n" + "=" * 84)
    print("同进程 5 次比对")
    print("=" * 84)
    base = runs[0].get("o") or []
    for i, r in enumerate(runs[1:], 2):
        o = r.get("o") or []
        diffs = [(k, base[k], o[k]) for k in range(min(len(base), len(o)))
                 if base[k] is not None and o[k] is not None and abs(base[k] - o[k]) > 1e-3]
        print(f"  第1次 vs 第{i}次: drawOps 差异 {len(diffs)}  "
              f"{'✅ 一致' if not diffs else '🔴 不一致'}")
        for k, a, b in diffs[:8]:
            print(f"      d{k}: {a} → {b}")

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    ct = [r.get("curTime") for r in runs]
    grp = [r.get("grp") for r in runs]
    print(f"  curTime: {ct}")
    print(f"  group:   {grp}")
    allsame = all(
        not [(k, (runs[0]['o'] or [])[k], (r['o'] or [])[k])
             for k in range(min(len(runs[0]['o'] or []), len(r['o'] or [])))
             if (runs[0]['o'] or [])[k] is not None and (r['o'] or [])[k] is not None
             and abs((runs[0]['o'] or [])[k] - (r['o'] or [])[k]) > 1e-3]
        for r in runs[1:])
    if allsame:
        print("  ✅ **同进程稳定** ⇒ 跨进程差异来自环境（加载时序），不是协议泄漏")
    else:
        print("  🔴 **同进程也不稳** ⇒ 冻结协议仍有泄漏，必须先修仪器")
    ws.close()
    return 0 if allsame else 1


if __name__ == "__main__":
    sys.exit(main())