# -*- coding: utf-8 -*-
"""l2d_savedparams_order.py — 严格验证 `_savedParameters` 的索引同序性（只读，CDP）。

上一版（l2d_index_audit.py ⑤）报了「0/5 通过」，但那可能是**探针 bug**：
  `setParameterValueById(name, v)` 只写**当前值**，`saveParameters()` 才写存档；
  没调 `core.update()` 就不会触发 saveParameters ⇒ saved 当然不变。

本版严格三步：
  ① 确认 `saveParameters` 是唯一的存档写者（打桩）
  ② 设值 → **调 core.update()** → 读 saved
  ③ 若 saved[getParameterIndex(name)] 变了而 saved[i] 没变 ⇒ 同序成立
  ⚠️ 关键：`coreModel.update()` **不触发** saveParameters（它在 vendor internalModel.update 里）。
     必须显式调 `core.saveParameters()`，否则存档永远不变 = 假阴性。

另外验证一个**更根本的问题**：
  `_savedParameters` 的长度是 582，与 `_parameterIds.length` 相同，
  但这不代表**同序** —— 要用「写一个唯一值，看哪个槽位变」来证明。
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
PORT = int(arg("--cdp", "9867"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_spo_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_savedparams_order'):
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

    # 停 ticker，避免自动 saveParameters 干扰
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.5)

    r = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const core=m.internalModel.coreModel;
      const ids=core._parameterIds||[];
      const sp=core._savedParameters;
      if(!sp) return {err:'无 _savedParameters'};

      const out={len:sp.length, idLen:ids.length, tests:[]};

      // ① saveParameters 是否是唯一存档写者
      let saveCalls=0;
      const origSave=core.saveParameters?core.saveParameters.bind(core):null;
      if(origSave){
        core.saveParameters=function(){ saveCalls++; return origSave(); };
      }
      out.hasSaveParams=!!origSave;

      // ② 逐个测：设唯一值 → update() → 看哪个槽位变
      const probes=[0,1,5,17,100,300];
      for(const k of probes){
        if(k>=ids.length) continue;
        const name=ids[k];
        const UNIQ=0.4321;   // 一个不会自然出现的值
        const before=sp.slice(0, ids.length);   // 快照
        try{ core.setParameterValueById(name, UNIQ); }catch(e){ continue; }
        try{ core.saveParameters && core.saveParameters(); }catch(e){}

        // 找出所有「变了」的槽位
        const changed=[];
        for(let i=0;i<sp.length;i++){
          if(Math.abs(sp[i]-before[i])>1e-9) changed.push({i:i, from:+before[i].toFixed(4),
                                                          to:+sp[i].toFixed(4)});
        }
        const expected=core.getParameterIndex(name);
        out.tests.push({
          k:k, name:name, expectedIdx:expected,
          changedSlots:changed.slice(0,6),
          changedCount:changed.length,
          sameOrder:(changed.length>0 && changed.some(c=>c.i===expected))
        });
        // 还原
        try{ core.setParameterValueById(name, before[k]); core.saveParameters && core.saveParameters(); }catch(e){}
      }

      if(origSave) core.saveParameters=origSave;
      out.saveCallCount=saveCalls;
      return out;
    })()""")

    # 恢复 ticker
    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("`_savedParameters` 同序性严格验证")
    print("=" * 90)
    print(f"  saved 长度 {r.get('len')} / _parameterIds 长度 {r.get('idLen')}")
    print(f"  `saveParameters` 存在: {r.get('hasSaveParams')}；本次共被调用 {r.get('saveCallCount')} 次")

    print(f"\n  {'k':>5}{'name':<16}{'getParameterIndex':>20}{'变化槽位数':>12}"
          f"{'期望槽位是否变':>16}   变化槽位")
    print("  " + "-" * 92)
    ok = 0
    for t in r.get("tests") or []:
        if t.get("sameOrder"):
            ok += 1
        slots = ",".join(str(c["i"]) for c in (t.get("changedSlots") or []))
        print(f"  {t['k']:>5}{t['name']:<16}{str(t['expectedIdx']):>20}"
              f"{t['changedCount']:>12}{'✅' if t.get('sameOrder') else '❌':>16}   [{slots}]")

    print(f"\n  ⇒ {ok}/{len(r.get('tests') or [])} 通过同序检验")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    if ok == len(r.get("tests") or []) and ok > 0:
        print("  ✅ `_savedParameters[i]` 与 `_parameterIds[i]` **同序**")
        print("     ⇒ 前端 `_savedParameters[getParameterIndex(p)] = v` 的写法是**正确**的")
        print("     ⇒ 上一版探针报「0/5」是**假阴性**（没调 update，saveParameters 未触发）")
    else:
        print(f"  ❌ 只有 {ok} 个通过 ⇒ 存档索引空间与参数索引**不同序**")
        print("     ⇒ 必须改用「名字 → 存档槽位」的显式映射，不能假定同序")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
