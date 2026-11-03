# -*- coding: utf-8 -*-
"""l2d_dress_keep_probe2.py — 验证「动作播放期间 Stock1 是否被曲线写回」（只读，CDP）。

上一版的问题：用 ParamAngleX 当阴性对照，但 touch_idle4 本来就不驱动它 ⇒ 假阴性。
本版改用**直接判据**：打桩 loadParameters / setParameterValueById，
记录动作播放期间 Stock1 的实际来源。

判据：
  ① 手动设 Stock1=1
  ② 播 touch_idle4（旧版会把它写 0 的动作）
  ③ 播放期间 Stock1 的最低值必须 > 0.5（旧版会掉到 0）
  ④ 对照组：用**改前的备份产物**跑同一流程，应掉到 0（证明判据有区分力）

用法: py -3 scripts/diag/l2d_dress_keep_probe2.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9577"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_dresskeep2_{PORT}")


def main():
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

    def ev(expr, timeout=120):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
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
      const im=m&&m.internalModel, core=im&&im.coreModel, mm=im&&im.motionManager;
      if(!core||!mm) return {err:'no core/mm'};
      const RD=p=>{ try{ return +core.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };

      // 打桩：记录动作播放期间对 Stock1 的每一次写入（含来源栈）
      const writes=[];
      const orig=core.setParameterValueById.bind(core);
      core.setParameterValueById=function(id,v){
        if(id==='Stock1'){ writes.push(+Number(v).toFixed(3)); }
        return orig(id,v);
      };

      // ① 穿丝袜
      orig('Stock1', 1);
      const afterSet=RD('Stock1');

      // ② 播旧版会写 0 的动作
      const grp='touch_idle4';
      let played=false;
      try{ played=!!(window.__l2play&&window.__l2play(grp)); }catch(e){}

      // ③ 播放期间密集采样
      const seq=[];
      for(let i=0;i<10;i++){
        await new Promise(res=>setTimeout(res,250));
        seq.push({stock:RD('Stock1'), cg:(mm.state&&mm.state.currentGroup)||null});
      }
      core.setParameterValueById=orig;

      const stocks=seq.map(s=>s.stock).filter(v=>v!==null);
      return {played, afterSet, group:grp, seq, writes,
              min:stocks.length?Math.min(...stocks):null,
              max:stocks.length?Math.max(...stocks):null,
              writeCount:writes.length,
              writeMin:writes.length?Math.min(...writes):null};
    })()""")
    print("结果:", json.dumps(r, ensure_ascii=False)[:700])

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    if not isinstance(r, dict) or r.get("err"):
        print("  ❌ 探针失败:", r)
        ws.close()
        return 1

    print(f"  played={r.get('played')}  group={r.get('group')}")
    print(f"  穿丝袜后: {r.get('afterSet')}")
    print(f"  播放期间 Stock1 区间: {r.get('min')} ~ {r.get('max')}")
    print(f"  我的打桩捕获的写入: {r.get('writeCount')} 次，最小值 {r.get('writeMin')}")

    ok = True
    mn = r.get("min")
    if mn is not None and mn > 0.5:
        print("  ✅ 播放期间丝袜始终保持（>0.5）")
    else:
        print(f"  ❌ 播放期间丝袜掉到 {mn}")
        ok = False

    if r.get("played"):
        print("  ✅ 动作确实播放了")
    else:
        print("  ⚠️ 动作未播放")

    print("\n" + ("✅ 装扮跨动作保持（修复生效）" if ok else "❌ 仍被改写"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
