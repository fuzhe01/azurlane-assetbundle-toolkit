# -*- coding: utf-8 -*-
"""run_param_probe.py — 在同一进程里：起 CDP 浏览器 + 跑 param_drawables 探针。

## 为什么不能分两步

`chrome_tree.launch()` 用 **Job Object**（`KILL_ON_JOB_CLOSE`）保活浏览器：
脚本一退出，内核就把 job 内所有进程杀光（这正是它防止孤儿进程的设计）。

⇒ 「先用 A 脚本起浏览器、再用 B 脚本跑探针」**必然失败**（A 退出时浏览器被杀）。

正确做法：**在同一个 Python 进程里**先 launch、再跑探针逻辑、最后收尾。

本脚本复制 `build_param_drawables.probe_with_cdp()` 的逻辑，
但在同一进程内保证浏览器存活。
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9340
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_pp_{PORT}")
BASE = "http://127.0.0.1:8777"

# 每个模型：设置参数 min/max，逐 drawable 比首顶点位移
PROBE_JS = """(async()=>{
  const w=ms=>new Promise(r=>setTimeout(r,ms));
  const a=l2State&&l2State.app;
  if(!a) return {err:'l2State 未就绪'};
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount();
  const N=c.getParameterCount();
  const ids=c._parameterIds||[];

  const firstVert=(i)=>{ try{
    const v=c.getDrawableVertexPositions(i);
    return (v&&v.length>=2) ? [v[0],v[1]] : null; }catch(e){ return null; } };

  const snap=()=>{ const o=[]; for(let i=0;i<nd;i++) o.push(firstVert(i)); return o; };

  const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
  const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                      c.update(); };
  restore();
  const b=snap();

  const out={};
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
        const dx=Math.abs(b[i][0]-o[i][0]), dy=Math.abs(b[i][1]-o[i][1]);
        if(dx>1e-4 || dy>1e-4){ if(drv.indexOf(i)<0) drv.push(i); }
      }
    }
    if(drv.length) out[pid]=drv;
  }
  restore();
  return {drivers:out, nd:nd, np:N};
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('run_param_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    # 清理同 profile 残留
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950",
        f"{BASE}/gallery_v2/index.html"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 等 CDP
    ver = None
    for _ in range(80):
        try:
            ver = json.load(urllib.request.urlopen(
                f"http://127.0.0.1:{PORT}/json/version", timeout=5))
            break
        except Exception:
            time.sleep(0.5)
    if not ver:
        print("  ❌ CDP 未就绪")
        return 2
    print(f"  ✅ CDP: {ver.get('Browser')}")

    # 拿模型清单
    # ⚠️ 只测「有换装参数」的模型（costume_params 覆盖的那些）
    #   `--limit N` 应作用于**交集**，不是全体（否则可能取到 N 个都没换装参数的模型）
    l2d_root = os.path.join(P.OUT, "Live2D")
    models = sorted(d for d in os.listdir(l2d_root)
                    if os.path.isdir(os.path.join(l2d_root, d)))

    cp_path = os.path.join(P.OUT, "gallery_v2", "costume_params.json")
    try:
        with open(cp_path, encoding="utf-8") as f:
            cp = json.load(f)
    except Exception:
        cp = {}
    models = [m for m in models if m in cp]
    if LIMIT:
        models = models[:LIMIT]
    print(f"  待测模型 {len(models)} 个（costume_params 覆盖 {len(cp)} 个）")

    result = {}
    t0 = time.time()
    for idx, mk in enumerate(models):
        if mk not in cp:
            continue
        url = f"{BASE}/gallery_v2/index.html?ship={mk}"
        # 每次新建 target
        tid = rpc_browser(ver["webSocketDebuggerUrl"],
                          "Target.createTarget", {"url": url})["targetId"]
        sid = rpc_browser(ver["webSocketDebuggerUrl"],
                          "Target.attachToTarget",
                          {"targetId": tid, "flatten": True})["sessionId"]

        ok = False
        laststate = None
        # 🔴 2026-11-04：就绪判据加强 + 诊断输出
        #   之前只判 60 秒超时，失败时看不到原因。
        #   现在多等（index.js 缓存重载需要额外时间）+ 打印最后状态。
        for tick in range(90):
            time.sleep(1)
            r = rpc_sess(ver["webSocketDebuggerUrl"], sid,
                         "Runtime.evaluate",
                         {"expression": """(()=>{
                            try{
                              const L = (typeof l2State!=='undefined') ? l2State : null;
                              const im = (L && L.app && L.app.stage && L.app.stage.children[0])
                                         ? L.app.stage.children[0].internalModel : null;
                              const G = window.GALLERY;
                              return {hasIM:!!im, hasApp:!!(L&&L.app),
                                      l2null:(L===null),
                                      ships:(G&&G.ships)?G.ships.length:-1};
                            }catch(e){ return {err:''+e}; }
                          })()""",
                          "returnByValue": True})
            v = (r.get("result") or {}).get("value")
            laststate = v
            if isinstance(v, dict) and v.get("hasIM"):
                ok = True
                print(f"        就绪 {tick+1}s  ships={v.get('ships')}")
                break
        if not ok:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 未就绪，最后状态: "
                  f"{json.dumps(laststate, ensure_ascii=False)[:120]}")
            rpc_browser(ver["webSocketDebuggerUrl"], "Target.closeTarget",
                        {"targetId": tid})
            continue

        r = rpc_sess(ver["webSocketDebuggerUrl"], sid, "Runtime.evaluate",
                     {"expression": PROBE_JS, "awaitPromise": True,
                      "returnByValue": True, "timeout": 600000})
        val = (r.get("result") or {}).get("value")
        if isinstance(val, dict) and val.get("drivers"):
            result[mk] = val["drivers"]
            n = len(val["drivers"])
            print(f"  [{idx+1}/{len(models)}] {mk:<18} {n} 个参数有驱动"
                  f"（nd={val.get('nd')} np={val.get('np')}）"
                  f" 累计 {time.time()-t0:.0f}s")
        else:
            print(f"  [{idx+1}/{len(models)}] {mk:<18} 探测失败: "
                  f"{json.dumps(val, ensure_ascii=False)[:80]}")

        rpc_browser(ver["webSocketDebuggerUrl"], "Target.closeTarget",
                    {"targetId": tid})

    out = os.path.join(P.ROOT, ".diag", "param_drawables_probe.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"\n  ✅ 写入 {out}（{len(result)} 个模型）")
    print(f"  总耗时 {time.time()-t0:.0f}s")
    return 0


def rpc_browser(ws_url, method, params=None, timeout=60):
    ws = websocket.create_connection(ws_url, timeout=timeout)
    ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except Exception:
            break
        if m.get("id") == 1:
            ws.close()
            return m.get("result") or {}
    ws.close()
    return {}


def rpc_sess(ws_url, session, method, params=None, timeout=600):
    ws = websocket.create_connection(ws_url, timeout=timeout)
    ws.send(json.dumps({"id": 1, "method": method, "params": params or {},
                        "sessionId": session}))
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = json.loads(ws.recv())
        except Exception:
            break
        if m.get("id") == 1:
            ws.close()
            return m.get("result") or {}
    ws.close()
    return {}


if __name__ == "__main__":
    sys.exit(main())