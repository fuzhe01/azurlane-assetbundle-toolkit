# -*- coding: utf-8 -*-
"""l2d_param_step_scan.py — 按**离散档位**扫描参数效果（只读，CDP）。

为什么要这个探针（本轮踩到的坑）：
  `l2d_param102_verify.py` 实测 Param102 从 0 改到 1，画面差异 **28.39%**；
  但 `l2d_param102_drives.py` 扫它的 range 端点（-10 → +10）却是 **0 变化**。
  ⇒ **多档位参数的端点可能都是"无效档"**，只看 min/max 会漏掉全部有效档位。

  参数中文名里就写着答案：`Param102【丝袜切换】`、`Param494 避让`、
  `Param500 丝袜避让` —— 带【】或 on/off 的多半是**开关**，值域宽但只有少数档有效。

本探针：对指定参数扫描一组候选档位（含 range 端点、中点、0/1/±1 等），
逐个测「可见性变化 + 顶点位移」，找出**真正改变渲染的档位**。

用法:
  py -3 scripts/diag/l2d_param_step_scan.py --port 8777 --ship ougen_8 --param Param102
  py -3 scripts/diag/l2d_param_step_scan.py --port 8777 --ship ougen_8 --param Param102 --param Param500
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
    out = []
    for i, a in enumerate(sys.argv):
        if a == n and i + 1 < len(sys.argv):
            out.append(sys.argv[i + 1])
    return out


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PARAMS = args_all("--param") or ["Param102"]
PORT = int(arg("--cdp", "9801"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_stepscan_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_param_step_scan'):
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

    # 先停 ticker，避免被其它写者干扰
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.4)

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const nd=core.getDrawableCount();
      const PARAMS=%s;

      const OP=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return core[fn](i);
          }
        }catch(e){}
        return null;
      };
      let parent=null;
      try{ parent=core._model.drawables.parentPartIndices; }catch(e){}

      const snapshot=()=>{
        const op=[], vp=[];
        for(let i=0;i<nd;i++){
          op.push(OP(i));
          try{ const v=core.getDrawableVertexPositions(i);
               vp.push(v&&v.length?[v[0],v[1]]:null); }catch(e){ vp.push(null); }
        }
        return {op:op, vp:vp};
      };
      const diffSnap=(A,B)=>{
        const ch=[], mv=[];
        for(let i=0;i<nd;i++){
          const pa=parent&&parent[i]>=0?parent[i]:-1;
          if(A.op[i]!==null&&B.op[i]!==null&&Math.abs(A.op[i]-B.op[i])>0.01)
            ch.push({i:i, part:pa, from:+A.op[i].toFixed(3), to:+B.op[i].toFixed(3)});
          if(A.vp[i]&&B.vp[i]){
            const d=Math.abs(A.vp[i][0]-B.vp[i][0])+Math.abs(A.vp[i][1]-B.vp[i][1]);
            if(d>0.01) mv.push({i:i, part:pa, d:+d.toFixed(3)});
          }
        }
        return {changed:ch, moved:mv};
      };

      const out={};
      for(const PID of PARAMS){
        const ix=core.getParameterIndex(PID);
        if(ix<0){ out[PID]={err:'参数不存在'}; continue; }
        const lo=core.getParameterMinimumValue(ix),
              hi=core.getParameterMaximumValue(ix),
              df=core.getParameterDefaultValue(ix);
        // 候选档位：端点、默认、0/1/-1、中点 —— 覆盖常见开关形态
        const cand=new Set([lo,hi,df,0,1,-1]);
        // 若值域是整数型（跨度 <= 20 且端点整数），枚举全部整数档
        if(Number.isInteger(lo)&&Number.isInteger(hi)&&(hi-lo)<=20){
          for(let v=lo;v<=hi;v++) cand.add(v);
        }
        const steps=[...cand].sort((x,y)=>x-y);

        // 基准：默认档
        core.setParameterValueById(PID, df); core.update();
        const base=snapshot();
        const per={};
        for(const v of steps){
          core.setParameterValueById(PID, v); core.update();
          const s=snapshot();
          const d=diffSnap(base,s);
          per[v]={opChanged:d.changed.length, opDetail:d.changed.slice(0,6),
                  vpMoved:d.moved.length, vpDetail:d.moved.slice(0,6)};
        }
        core.setParameterValueById(PID, df); core.update();
        out[PID]={lo:lo, hi:hi, df:df, steps:steps, per:per};
      }
      return out;
    })()""" % json.dumps(PARAMS))

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    # 部件名映射
    names = {}
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        names = (md.get(SHIP) or {}).get("parts") or {}

    for PID, d in r.items():
        print("=" * 84)
        print(f"{PID}：值域 [{d.get('lo')}, {d.get('hi')}]  默认 {d.get('df')}")
        print("=" * 84)
        print(f"{'档位':>8}{'opacity 变化件数':>18}{'顶点移动件数':>16}   说明")
        print("-" * 84)
        for v in d.get("steps") or []:
            p = (d.get("per") or {}).get(v) or (d.get("per") or {}).get(str(v))
            if not p:
                continue
            oc, vm = p.get("opChanged", 0), p.get("vpMoved", 0)
            mark = ""
            if oc or vm:
                mark = "★ 有效档"
            print(f"{str(v):>8}{oc:>18}{vm:>16}   {mark}")

        # 找出最有效的档位，列出它影响的部件
        best = None
        for v in d.get("steps") or []:
            p = (d.get("per") or {}).get(v) or (d.get("per") or {}).get(str(v))
            if not p:
                continue
            score = p.get("opChanged", 0) + p.get("vpMoved", 0)
            if best is None or score > best[1]:
                best = (v, score, p)
        if best and best[1] > 0:
            print(f"\n  最有效档位 = {best[0]}（{best[1]} 件受影响）")
            parts = set()
            for c in (best[2].get("opDetail") or []):
                if c.get("part", -1) >= 0:
                    parts.add(c["part"])
            for c in (best[2].get("vpDetail") or []):
                if c.get("part", -1) >= 0:
                    parts.add(c["part"])
            if parts:
                print("  涉及部件:")
                for p in sorted(parts):
                    print(f"    Part{p:<6} {names.get('Part'+str(p), '（无中文名）')}")
        print()

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())