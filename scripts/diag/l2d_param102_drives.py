# -*- coding: utf-8 -*-
"""l2d_param102_drives.py — 实测 Param102 驱动哪些 drawable，并映射到部件名（只读，CDP）。

背景（决定性发现）：
  部件里有**两套腿件**：
    Part136 丝袜大腿    Part137 全光腿
    Part264 全丝袜      Part266 无丝袜     Part289 全丝袜
    Part291 脱丝袜      Part96  新的腿
  ⇒ 用户说的「穿/不穿丝袜两套动画」很可能 = 这两套件的可见性切换，
     而 `Param102【丝袜切换】` 就是开关。

本脚本实测：
  A 把 Param102 从 min 扫到 max，记录所有 drawable 的 opacity 变化
  B 用 parentPartIndices 把这些 drawable 映射到部件序号
  C 输出「Param102 控制的部件清单」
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
PORT = int(arg("--cdp", "9799"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_p102d_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_param102_drives'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    def ev(expr, timeout=180):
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
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const nd=core.getDrawableCount();

      const OP=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return core[fn](i);
          }
        }catch(e){}
        return null;
      };

      const PID = %r;
      const ix=core.getParameterIndex(PID);
      if(ix<0) return {err:'无 '+PID};
      const lo=core.getParameterMinimumValue(ix), hi=core.getParameterMaximumValue(ix);

      const snapOp=()=>{ const o=[]; for(let i=0;i<nd;i++) o.push(OP(i)); return o; };

      // 记录 parentPartIndices（drawable → part）
      let parent=null;
      try{ parent=core._model.drawables.parentPartIndices; }catch(e){}
      let partIds=null;
      try{ partIds=(core._partIds||[]).slice(); }catch(e){}

      core.setParameterValueById(PID, lo); core.update();
      const A=snapOp();
      core.setParameterValueById(PID, hi); core.update();
      const B=snapOp();

      const changed=[];
      for(let i=0;i<nd;i++){
        if(A[i]===null||B[i]===null) continue;
        if(Math.abs(A[i]-B[i])>0.01) changed.push({i:i, from:+A[i].toFixed(3), to:+B[i].toFixed(3),
                                                   part:(parent&&parent[i]>=0)?parent[i]:-1});
      }

      // 同时看顶点位移
      const VP=(i)=>{ try{ const v=core.getDrawableVertexPositions(i);
        return v&&v.length?[v[0],v[1]]:null; }catch(e){ return null; } };
      core.setParameterValueById(PID, lo); core.update();
      const VA=[]; for(let i=0;i<nd;i++) VA.push(VP(i));
      core.setParameterValueById(PID, hi); core.update();
      const VB=[]; for(let i=0;i<nd;i++) VB.push(VP(i));
      const moved=[];
      for(let i=0;i<nd;i++){
        if(!VA[i]||!VB[i]) continue;
        const d=Math.abs(VA[i][0]-VB[i][0])+Math.abs(VA[i][1]-VB[i][1]);
        if(d>0.01) moved.push({i:i, d:+d.toFixed(3),
                               part:(parent&&parent[i]>=0)?parent[i]:-1});
      }

      return {pid:PID, lo:lo, hi:hi, nd:nd,
              opacityChanged:changed, vertexMoved:moved.length,
              vertexMovedSample:moved.slice(0,20),
              partIds:partIds?partIds.slice(0,0):null};
    })()""" % "Param102")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print(f"Param102 值域 [{r.get('lo')}, {r.get('hi')}]，共 {r.get('nd')} 个 drawable\n")

    print("=" * 84)
    print("Param102 改变可见性（opacity 变化）的 drawable")
    print("=" * 84)
    for c in r.get("opacityChanged") or []:
        print(f"  drawable {c['i']:<5} part={c['part']:<5} opacity {c['from']} → {c['to']}")

    print(f"\n顶点移动的 drawable: {r.get('vertexMoved')} 件")
    for c in (r.get("vertexMovedSample") or [])[:12]:
        print(f"  drawable {c['i']:<5} part={c['part']:<5} 位移 {c['d']}")

    # 输出部件号 → 名称映射（供人工核对）
    print("\n" + "=" * 84)
    print("涉及的部件号（用 l2d_runtime_meta.json 的 parts 段查名字）")
    print("=" * 84)
    parts = set()
    for c in (r.get("opacityChanged") or []):
        if c["part"] >= 0:
            parts.add(c["part"])
    for c in (r.get("vertexMovedSample") or []):
        if c["part"] >= 0:
            parts.add(c["part"])
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    names = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        e = md.get(SHIP) or {}
        names = e.get("parts") or {}
    for p in sorted(parts):
        key = f"Part{p}"
        print(f"  Part{p:<6} {names.get(key, '（无中文名）')}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())