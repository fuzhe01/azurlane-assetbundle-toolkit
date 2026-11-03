# -*- coding: utf-8 -*-
"""run_param_probe2.py — param_drawables 探针（单连接版，修 sessionId 失效）。

## 上一版为什么全失败

`rpc_sess()` 每次调用都**新建 websocket 连接**，但 `Target.attachToTarget`
返回的 `sessionId` 是绑定在**原连接**上的 ⇒ 新连接发带 sessionId 的请求
拿不到任何响应（返回 `{}` / `value=null`）。

## 本版做法

不用 `Target.attachToTarget` / sessionId。
改为：createTarget 后，从 `/json` 列表里找到那个 target 的
`webSocketDebuggerUrl`，**直连该 page**（page 级连接不需要 sessionId）。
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9400
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_pp2_{PORT}")
BASE = "http://127.0.0.1:8777"

PROBE_JS = """(async()=>{
  const w=ms=>new Promise(r=>setTimeout(r,ms));
  const a=l2State&&l2State.app;
  if(!a) return {err:'l2State.app 不存在'};
  const m=a.stage.children[0];
  const im=m&&m.internalModel;
  if(!im) return {err:'internalModel 不存在'};
  const c=im.coreModel;
  const nd=c.getDrawableCount();
  const N=c.getParameterCount();
  const ids=c._parameterIds||[];

  const firstVert=(i)=>{ try{
    const v=c.getDrawableVertexPositions(i);
    return (v&&v.length>=2) ? [v[0],v[1]] : null; }catch(e){ return null; } };
  const snap=()=>{ const o=[]; for(let i=0;i<nd;i++) o.push(firstVert(i)); return o; };

  /* 停 ticker 做确定性扫描（呼吸/物理会干扰顶点） */
  try{ a.ticker.stop(); }catch(e){}
  const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
  const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                      c.update(); };
  restore();
  const b=snap();

  const drivers={};
  for(let p=0;p<N;p++){
    const pid=String(ids[p]||('Param'+p));
    const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
    const drv=[];
    for(const target of [lo,hi]){
      if(Math.abs(target-baseVals[p])<1e-9) continue;
      restore();
      c.setParameterValueByIndex(p, target);
      c.update();
      const o=snap();
      for(let i=0;i<nd;i++){
        if(!b[i]||!o[i]) continue;
        if(Math.abs(b[i][0]-o[i][0])>1e-4 || Math.abs(b[i][1]-o[i][1])>1e-4){
          if(drv.indexOf(i)<0) drv.push(i);
        }
      }
    }
    if(drv.length) drivers[pid]=drv;
  }
  restore();
  try{ a.ticker.start(); }catch(e){}
  return {drivers:drivers, nd:nd, np:N};
})()"""

READY_JS = """(()=>{
  try{
    const L = (typeof l2State!=='undefined') ? l2State : null;
    const im = (L && L.app && L.app.stage && L.app.stage.children[0])
               ? L.app.stage.children[0].internalModel : null;
    const G = window.GALLERY;
    return {hasIM:!!im, hasApp:!!(L&&L.app), l2null:(L===null),
            ships:(G&&G.ships)?G.ships.length:-1,
            cg:(im&&im.motionManager.state)?im.motionManager.state.currentGroup:null};
  }catch(e){ return {err:''+e}; }
})()"""


def page_rpc(ws, st, method, params=None, timeout=60):
    st[0] += 1
    mid = st[0]
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except Exception:
            return None
        if m.get("id") == mid:
            return m.get("result")
    return None


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    l2d_root = os.path.join(P.OUT, "Live2D")
    models = sorted(d for d in os.listdir(l2d_root)
                    if os.path.isdir(os.path.join(l2d_root, d)))
    cp_path = os.path.join(P.OUT, "gallery_v2", "costume_params.json")
    with open(cp_path, encoding="utf-8") as f:
        cp = json.load(f)
    models = [m for m in models if m in cp]
    if LIMIT:
        models = models[:LIMIT]

    out_path = os.path.join(P.ROOT, ".diag", "param_drawables_probe.json")
    result = {}
    if os.path.isfile(out_path):
        try:
            with open(out_path, encoding="utf-8") as f:
                result = json.load(f)
        except Exception:
            result = {}

    t0 = time.time()
    for idx, mk in enumerate(models):
        if mk in result:
            continue
        url = f"{BASE}/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}"
        # 起一个专用临时 profile 的浏览器（每个模型独立，避免状态残留）
        prof = os.path.join(P.ROOT, ".diag", "pp2", mk)
        lps = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               "Where-Object { $_.CommandLine -like '*%s*' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
               % prof.replace("\\", "\\\\"))
        subprocess.run(["powershell.exe", "-NoProfile", "-Command", lps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        bport = PORT + (idx % 20) * 2
        chrome_tree.launch([
            P.CHROME, f"--remote-debugging-port={bport}", "--remote-allow-origins=*",
            f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
            "--headless=new", "--window-size=1400,950", url],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        ws = None
        for _ in range(60):
            try:
                for t in json.load(urllib.request.urlopen(
                        f"http://127.0.0.1:{bport}/json")):
                    if "gallery_v2" not in t.get("url", ""):
                        continue
                    if t.get("webSocketDebuggerUrl"):
                        ws = websocket.create_connection(
                            t["webSocketDebuggerUrl"], timeout=90)
                        break
            except Exception:
                pass
            if ws:
                break
            time.sleep(0.5)
        if not ws:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 打不开页面")
            continue

        st = [0]
        state = None
        for tick in range(60):
            time.sleep(0.6)
            r = page_rpc(ws, st, "Runtime.evaluate",
                         {"expression": READY_JS, "returnByValue": True}, 20)
            state = (r or {}).get("result", {}).get("value")
            if isinstance(state, dict) and state.get("hasIM"):
                break
        if not (isinstance(state, dict) and state.get("hasIM")):
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 未就绪: "
                  f"{json.dumps(state, ensure_ascii=False)[:110]}")
            ws.close()
            continue

        r = page_rpc(ws, st, "Runtime.evaluate",
                     {"expression": PROBE_JS, "awaitPromise": True,
                      "returnByValue": True, "timeout": 600000}, 600)
        val = (r or {}).get("result", {}).get("value")
        if isinstance(val, dict) and val.get("drivers"):
            result[mk] = val["drivers"]
            print(f"  [{idx+1}/{len(models)}] {mk:<18} {len(val['drivers'])} 参数"
                  f"（nd={val.get('nd')} np={val.get('np')}）"
                  f" 累计 {time.time()-t0:.0f}s")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False)
        else:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 探测失败: "
                  f"{json.dumps(val, ensure_ascii=False)[:110]}")
        ws.close()

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"\n  ✅ {out_path}（{len(result)} 个模型）  总耗时 {time.time()-t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())