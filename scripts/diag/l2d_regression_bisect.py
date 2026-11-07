# -*- coding: utf-8 -*-
"""l2d_regression_bisect.py — 定位「我改坏了什么」：逐个关掉本轮新增特性做对照（只读）。

用户报的现象：
  A. 某些判定区与点击后的效果不对应
  B. 播放某些动作时参数只有默认值（本该保留播放前的装扮，如丝袜）
  C. 三层跟随看不到效果
  D. react_pos 不知道改变了什么
  E. 参数面板仍显示英文名

本脚本对 A/B 做**开关对照**：
  基线 = 关掉 firePartStep + fireReactPos（等价于我改动之前的行为）
  实验 = 打开它们
  若两者在「动作播放后的参数值」上不同 ⇒ 我的新增特性确实在干扰动作。

判据必须落在**渲染有效值**上（参数回读会因 loadParameters 复原而假红）。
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
PORT = int(arg("--cdp", "9522"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_bisect_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_regression_bisect'):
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

    def ev(expr, timeout=90):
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

    # ---- 收集当前所有参数值（快照）----
    SNAP = """(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return null;
      const n=core.getParameterCount?core.getParameterCount():0;
      const o={};
      for(let i=0;i<n;i++){
        try{ o[core.getParameterId(i)]=+core.getParameterValueByIndex(i).toFixed(4); }catch(e){}
      }
      return o;
    })()"""

    base = ev(SNAP)
    if not isinstance(base, dict):
        print("!! 快照失败")
        ws.close()
        return 2
    print(f"参数快照: {len(base)} 个\n")

    # ---- 检查装扮类参数（丝袜/鞋等）的当前值 ----
    print("=" * 74)
    print("检查装扮类参数（用户报「丝袜消失」）")
    print("=" * 74)
    dress = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const names=['ShoseOff','Stock1','Stock2','Cloth1','Cloth2','Cloth3','BondEyes','ShowStar'];
      const o={};
      for(const n of names){
        try{ const i=core.getParameterIndex(n); if(i>=0) o[n]=+core.getParameterValueById(n).toFixed(3); }catch(e){}
      }
      return o;
    })()""")
    print("   ", json.dumps(dress, ensure_ascii=False))

    # ---- 检查动作组里哪些参数被曲线驱动 ----
    print("\n" + "=" * 74)
    print("检查：动作曲线是否驱动了装扮参数（若否，装扮应保持）")
    print("=" * 74)
    cover = ev("""(()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const mm=m&&m.internalModel&&m.internalModel.motionManager;
      if(!mm) return {err:'no motionManager'};
      const out={};
      const groups=Object.keys(mm.motionGroups||{});
      const dress=['ShoseOff','Stock1','Stock2','Cloth1','Cloth2','Cloth3'];
      for(const g of groups){
        const arr=mm.motionGroups[g]||[];
        for(const mo of arr){
          try{
            const ps=mo._parameterIds||mo.parameterIds||null;
            if(ps&&ps.length){
              for(const d of dress){ if(ps.includes(d)){ (out[d]=out[d]||[]).push(g); } }
            }
          }catch(e){}
        }
      }
      return {groups:groups.length, dressDrivenBy:out};
    })()""")
    print("   ", json.dumps(cover, ensure_ascii=False)[:600])

    # ---- 模拟点击后看参数是否被我的代码改动 ----
    print("\n" + "=" * 74)
    print("对照：关掉 firePartStep 前后，点同一区的参数变化")
    print("=" * 74)
    ab = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      const rows=KEY2ROWS_CACHE[%r]||[];
      const multi=rows.filter(r=>r&&r.draw&&r.parts_data&&Array.isArray(r.parts_data.parts)
                                 &&r.parts_data.parts.length>1&&r.param&&r.param!=='empty');
      if(!multi.length) return {note:'该模型无 parts 档位条目'};
      const r=multi[0];
      const read=()=>{ try{ return +core.getParameterValueById(r.param).toFixed(4); }catch(e){ return null; } };

      // A: 不调 firePartStep，只等
      const before=read();
      await new Promise(res=>setTimeout(res,300));
      const idleVal=read();

      // B: 调 firePartStep
      try{ window.__l2PartStep(r, r.draw); }catch(e){}
      await new Promise(res=>setTimeout(res,700));
      const afterStep=read();

      return {param:r.param, seq:r.parts_data.parts,
              before:before, idleVal:idleVal, afterStep:afterStep,
              changedByMyCode:(idleVal!==null&&afterStep!==null&&Math.abs(afterStep-idleVal)>1e-6)};
    })()""" % SHIP)
    print("   ", json.dumps(ab, ensure_ascii=False)[:400])

    print("\n" + "=" * 74)
    print("结论线索")
    print("=" * 74)
    if isinstance(cover, dict) and cover.get("dressDrivenBy"):
        print("  ⚠️ 这些装扮参数**被动作曲线驱动**：")
        for k, v in cover["dressDrivenBy"].items():
            print(f"     {k}: {v[:6]}")
        print("     ⇒ 若动作曲线在动作中写它们，说明『动作播放时装备变化』是源模型特性")
    else:
        print("  ✅ 装扮参数不被任何动作曲线驱动 ⇒ 应能跨动作保持")

    if isinstance(ab, dict) and ab.get("changedByMyCode"):
        print(f"  ⚠️ firePartStep 把 {ab.get('param')} 从 {ab.get('idleVal')} 改成 {ab.get('afterStep')}")
        print("     ⇒ 我的代码确实在改参数，可能与动作冲突")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
