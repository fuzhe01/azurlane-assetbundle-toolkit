# -*- coding: utf-8 -*-
"""l2d_stock_drives.py — 查 Stock1/Stock2/Param500 各驱动哪些 drawable 及部件（只读，CDP）。

为什么要这个（上一版可能映射错了）：
  `l2d_find_part_driver.py` / `l2d_param_step_scan.py` 用 `Part{parent[i]}` 去查中文名，
  但那假定了 `core._partIds[n] === 'Part'+n`。若两者顺序不一致，部件名就是错的
  （实测 Param500「丝袜避让」被映射成「左手臂/体后发/腿环」，很可疑）。

本脚本：
  1. 先验证 `_partIds[n]` 与 `Part{n}` 是否一一对应
  2. 对目标参数，列出它影响的 drawable → **用 _partIds 取真实部件名**
  3. 并列出这些 drawable 的 opacity 初值（区分"本来就隐藏"与"被参数控制"）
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


def args_all(n):
    return [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == n and i + 1 < len(sys.argv)]


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PARAMS = args_all("--param") or ["Stock1", "Stock2", "Param500"]
PORT = int(arg("--cdp", "9823"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_stockd_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_stock_drives'):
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

    # ① 验证部件索引映射
    p1 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const core=a.stage.children[0].internalModel.coreModel;
      const ids=core._partIds||[];
      const n=core.getPartCount();
      const mismatch=[];
      for(let i=0;i<Math.min(n,40);i++){
        if(ids[i]!==('Part'+i)) mismatch.push({i:i, id:ids[i]});
      }
      return {partCount:n, first20:ids.slice(0,12),
              mismatchAtFirst40:mismatch.length, samples:mismatch.slice(0,6)};
    })()""")
    print("① 部件索引映射验证:")
    print("   ", json.dumps(p1, ensure_ascii=False)[:400])

    # ② 目标参数驱动集
    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const core=a.stage.children[0].internalModel.coreModel;
      const nd=core.getDrawableCount();
      const ids=core._partIds||[];
      let parent=null;
      try{ parent=core._model.drawables.parentPartIndices; }catch(e){}

      const OP=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return core[fn](i);
          }
        }catch(e){}
        return null;
      };
      const partName=(i)=> parent&&parent[i]>=0 && ids[parent[i]] ? ids[parent[i]] : ('Part?'+i);

      const out={};
      for(const PID of %s){
        const ix=core.getParameterIndex(PID);
        if(ix<0){ out[PID]={err:'不存在'}; continue; }
        const lo=core.getParameterMinimumValue(ix), hi=core.getParameterMaximumValue(ix);
        const df=core.getParameterDefaultValue(ix);
        const cand=[lo,hi,df,0,1,-1].filter(v=>v>=lo-1e-9&&v<=hi+1e-9);
        const uniq=[...new Set(cand)];

        core.setParameterValueById(PID, df); core.update();
        const A=[], AV=[];
        for(let i=0;i<nd;i++){ A.push(OP(i));
          try{ const v=core.getDrawableVertexPositions(i); AV.push(v&&v.length?[v[0],v[1]]:null); }
          catch(e){ AV.push(null); } }

        const hits=[];
        for(const v of uniq){
          core.setParameterValueById(PID, v); core.update();
          for(let i=0;i<nd;i++){
            const o=OP(i);
            if(A[i]!==null&&o!==null&&Math.abs(o-A[i])>0.01){
              hits.push({i:i, part:partName(i), step:v, from:+A[i].toFixed(3), to:+o.toFixed(3)});
            }
          }
        }
        // 顶点移动（取 hi 档）
        core.setParameterValueById(PID, hi); core.update();
        const moved=[];
        for(let i=0;i<nd;i++){
          if(!AV[i]) continue;
          try{ const v=core.getDrawableVertexPositions(i);
            if(v&&v.length){ const d=Math.abs(v[0]-AV[i][0])+Math.abs(v[1]-AV[i][1]);
              if(d>0.01) moved.push({i:i, part:partName(i), d:+d.toFixed(3)}); } }catch(e){}
        }
        core.setParameterValueById(PID, df); core.update();
        out[PID]={lo:lo, hi:hi, df:df, steps:uniq,
                  opacityHits:hits.slice(0,30), opacityHitCount:hits.length,
                  vertexMovedCount:moved.length, vertexMoved:moved.slice(0,15)};
      }
      return out;
    })()""" % json.dumps(PARAMS))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    # 部件中文名
    names = {}
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        names = (md.get(SHIP) or {}).get("parts") or {}

    for PID, d in r.items():
        print("\n" + "=" * 84)
        print(f"{PID}: 值域 [{d.get('lo')}, {d.get('hi')}] 默认 {d.get('df')} 档位 {d.get('steps')}")
        print("=" * 84)
        print(f"  opacity 变化 {d.get('opacityHitCount')} 件:")
        seen = set()
        for h in d.get("opacityHits") or []:
            key = (h["part"], h["step"])
            if key in seen:
                continue
            seen.add(key)
            cn = names.get(h["part"], "（无中文名）")
            print(f"    {h['part']:<12} {cn:<24} 档{h['step']:<5} drawable{h['i']:<5} "
                  f"op {h['from']} → {h['to']}")
        print(f"  顶点移动 {d.get('vertexMovedCount')} 件（取最高档）:")
        seen2 = set()
        for m in d.get("vertexMoved") or []:
            if m["part"] in seen2:
                continue
            seen2.add(m["part"])
            cn = names.get(m["part"], "（无中文名）")
            print(f"    {m['part']:<12} {cn:<24} drawable{m['i']:<5} 位移 {m['d']}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())