# -*- coding: utf-8 -*-
"""l2d_find_part_driver.py — 反查「哪个参数控制指定部件的可见性」（只读，CDP）。

动机（用户第 2 点）：
  「游戏里 touch_drag1/2/3 会根据之前是否穿丝袜，播放对应的不穿丝袜或穿丝袜的动画。」
  已找到两套腿件：`Part136 丝袜大腿`、`Part137 全光腿`、`Part264/289 全丝袜`、`Part266 无丝袜`。
  ⇒ 需要找到**切换这两套件的参数**，才能理解游戏怎么选动画。

  而 `Param102【丝袜切换】` 经 step_scan 实测**所有档位 0 变化** ⇒ 它不是开关。

方法（反向扫描）：
  1. 用 parentPartIndices 把「目标部件」映射到它名下的 drawable 索引
  2. 遍历全部参数，每个扫一组候选档位（min/max/默认/0/1/-1）
  3. 记录哪些参数能让目标 drawable 的 **opacity** 变化

用法:
  py -3 scripts/diag/l2d_find_part_driver.py --port 8777 --ship ougen_8 --partname 丝袜
  py -3 scripts/diag/l2d_find_part_driver.py --port 8777 --ship ougen_8 --part 136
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
PARTNAME = arg("--partname", "丝袜")
PARTS = [int(x) for x in args_all("--part")]
PORT = int(arg("--cdp", "9812"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_partdriver_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_find_part_driver'):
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

    def ev(expr, timeout=600):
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

    # 解析目标部件号
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    names = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        names = (md.get(SHIP) or {}).get("parts") or {}

    targets = list(PARTS)
    if not targets:
        for k, v in names.items():
            if PARTNAME in str(v):
                try:
                    targets.append(int(str(k).replace("Part", "")))
                except ValueError:
                    pass
    print(f"目标部件: {[(p, names.get('Part'+str(p), '?')) for p in targets]}\n")

    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.4)

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, core=im.coreModel;
      const nd=core.getDrawableCount();
      const TARGETS=%s;

      let parent=null;
      try{ parent=core._model.drawables.parentPartIndices; }catch(e){}
      if(!parent) return {err:'拿不到 parentPartIndices'};

      // 目标部件名下的 drawable 索引
      const want=[];
      for(let i=0;i<nd;i++){
        if(TARGETS.includes(parent[i])) want.push(i);
      }
      if(!want.length) return {err:'目标部件名下没有 drawable'};

      const OP=(i)=>{
        try{
          for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
            if(typeof core[fn]==='function') return core[fn](i);
          }
        }catch(e){}
        return null;
      };
      const snap=()=>{ const o=[]; for(const i of want) o.push(OP(i)); return o; };

      const n=core.getParameterCount();
      const ids=core._parameterIds||[];
      const hits=[];
      for(let pi=0;pi<n;pi++){
        const pid=ids[pi]||('Param'+pi);
        let lo,hi,df,saved;
        try{
          lo=core.getParameterMinimumValue(pi); hi=core.getParameterMaximumValue(pi);
          df=core.getParameterDefaultValue(pi); saved=core.getParameterValueByIndex(pi);
        }catch(e){ continue; }
        const cand=[lo,hi,df,0,1,-1].filter(v=>v>=lo-1e-9&&v<=hi+1e-9);
        if(Number.isInteger(lo)&&Number.isInteger(hi)&&(hi-lo)<=12){
          for(let v=lo;v<=hi;v++) if(!cand.includes(v)) cand.push(v);
        }
        core.setParameterValueById(pid, df); core.update();
        const base=snap();
        let best=null, bestStep=null;
        for(const v of cand){
          core.setParameterValueById(pid, v); core.update();
          const s=snap();
          let ch=0;
          for(let k=0;k<s.length;k++){
            if(base[k]!==null&&s[k]!==null&&Math.abs(base[k]-s[k])>0.01) ch++;
          }
          if(ch>0 && (best===null||ch>best)){ best=ch; bestStep=v; }
        }
        core.setParameterValueById(pid, saved); core.update();
        if(best) hits.push({pid:pid, changed:best, atStep:bestStep, of:want.length});
      }
      return {targets:TARGETS, wantDrawables:want.length, hits:hits,
              paramCount:n};
    })()""" % json.dumps(targets))

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print(f"目标部件名下的 drawable: {r.get('wantDrawables')} 个")
    print(f"扫描了 {r.get('paramCount')} 个参数\n")

    print("=" * 84)
    print("能让目标部件 opacity 变化的参数")
    print("=" * 84)
    hits = r.get("hits") or []
    if not hits:
        print("  （没有任何单个参数能改变目标部件的可见性）")
        print("  ⇒ 它可能由「部件级 opacity」或「遮罩」控制，不是参数")
    for h in sorted(hits, key=lambda x: -x["changed"]):
        nm = None
        try:
            nm = None
        except Exception:
            pass
        print(f"  {h['pid']:<18} 档位 {h['atStep']:<6} 改变 {h['changed']}/{h['of']} 件")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())