# -*- coding: utf-8 -*-
"""l2d_dual_shoe_runtime.py — 运行时实测：哪个参数真的同时驱动两只鞋（只读，CDP）。

前两步结论：
  · `ship_l2d.json`：TouchDrag17 只绑 `ShoseOff`，无「一区多参数」记录
  · Unity 源包：鞋相关部件 4 个（Part268 脱鞋 / Part293 脱鞋子 / Part147 第二个鞋子 /
    Part128 脚踝带子），鞋相关参数成对（Param325/326/327/328/329/341 + ShoseOff）

本脚本用**顶点位移**判定：逐个把候选参数从 min 扫到 max，
统计每个 drawable 的顶点是否移动，找出「同时驱动两只鞋」的参数。

判据（不靠猜）：
  对每个候选参数 P：
    · 记录 P 在 min/max 时，全部 842 个 drawable 的顶点位置
    · 变化的 drawable 集合 = P 实际驱动的东西
    · 若该集合里**同时包含两只鞋的部件**，则 P 是联动开关

用法: py -3 scripts/diag/l2d_dual_shoe_runtime.py --port 8777 --ship ougen_8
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

CANDS = ["ShoseOff", "Param325", "Param326", "Param327", "Param328",
         "Param329", "Param341", "Param233", "Param352", "Stock1", "Stock2"]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9599"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_shoe_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_dual_shoe_runtime'):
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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const CANDS=%s;
      const nd=core.getDrawableCount();

      // 取全部 drawable 的顶点指纹（用于判断"谁动了"）
      const snap=()=>{
        const out=[];
        for(let i=0;i<nd;i++){
          try{
            const v=core.getDrawableVertexPositions(i);
            if(!v||!v.length){ out.push(null); continue; }
            // 只取前 8 个分量做指纹，够判断位移
            out.push([v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7]]);
          }catch(e){ out.push(null); }
        }
        return out;
      };
      const diff=(A,B)=>{
        const moved=[];
        for(let i=0;i<nd;i++){
          const a=A[i],b=B[i];
          if(!a||!b) continue;
          let d=0; for(let k=0;k<a.length;k++){ const x=Math.abs(a[k]-b[k]); if(x>d)d=x; }
          if(d>1e-4) moved.push(i);
        }
        return moved;
      };

      const results={};
      for(const pid of CANDS){
        let ix=-1;
        try{ ix=core.getParameterIndex(pid); }catch(e){}
        if(ix<0){ results[pid]={skip:'参数不存在'}; continue; }
        const lo=core.getParameterMinimumValue(ix), hi=core.getParameterMaximumValue(ix);
        let saved=null;
        try{ saved=core.getParameterValueByIndex(ix); }catch(e){}
        // 扫 lo
        core.setParameterValueById(pid, lo); core.update();
        const A=snap();
        // 扫 hi
        core.setParameterValueById(pid, hi); core.update();
        const B=snap();
        // 还原
        if(saved!==null){ core.setParameterValueById(pid, saved); core.update(); }
        const moved=diff(A,B);
        results[pid]={lo:lo, hi:hi, movedCount:moved.length, moved:moved.slice(0,40)};
      }
      return {drawables:nd, results:results};
    })()""" % json.dumps(CANDS))
    print("=" * 88)
    print("各候选参数从 min 扫到 max 时，有多少 drawable 移动")
    print("=" * 88)
    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1
    res = r.get("results") or {}
    for pid in CANDS:
        d = res.get(pid) or {}
        if d.get("skip"):
            print(f"  {pid:<12} {d['skip']}")
            continue
        print(f"  {pid:<12} [{d.get('lo')},{d.get('hi')}] 移动 {d.get('movedCount'):>4} 件"
              f"  样例 {d.get('moved',[])[:12]}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    movers = {p: d.get("movedCount", 0) for p, d in res.items() if not d.get("skip")}
    if movers:
        top = sorted(movers.items(), key=lambda x: -x[1])[:5]
        print("  影响面最大的参数:")
        for p, n in top:
            print(f"    {p:<12} {n} 件")
        print("\n  ⚠️ 要判定「是否同时驱动两只鞋」，需要把 moved 的 drawable 索引")
        print("     映射到部件名（Part147 第二个鞋子 / Part293 脱鞋子）。")
        print("     下一步用部件名反查这些索引的 parentPartIndices。")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
