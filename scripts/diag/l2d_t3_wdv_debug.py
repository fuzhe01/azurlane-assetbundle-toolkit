# -*- coding: utf-8 -*-
"""l2d_t3_wdv_debug.py — 查 _writeDefaults 为何没清掉 Param352（只读，CDP）。

已知：
  · 前端已有 `_writeDefaults(g)`，判据是「目标变体没有曲线的参数 ⇒ 清回默认值」
  · 我的 A/B 证明：手动按「只清上一变体专有的非零构图」清掉 19 个参数，
    画面从差 82% 降到 9.86% ⇒ 判据有效
  · 但实测 `idle9 → idle2` 后 `Param352` 仍是 1 ⇒ `_writeDefaults` **没生效或没覆盖**

三个可能：
  H1 `paramSets['idle2']` 里**包含** Param352（判据认为「它自己有曲线」，跳过）
  H2 `_writeDefaults` 调用失败（`_wdvDbg` 会有 ERR / NO_PARAMSETS）
  H3 写了但被 motion 曲线或别处覆盖回来

本脚本只读诊断这三条。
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
PORT = int(arg("--cdp", "10001"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3wdvdbg_{PORT}")


def main():
    ps = "$ErrorActionPreference='SilentlyContinue';Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE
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
    time.sleep(3.0)
    print(f"== 模型就绪 ({SHIP})\n")

    # ① paramSets 是否含 Param352
    r1 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const PS=(typeof paramSets!=='undefined')?paramSets:null;
      if(!PS) return {err:'paramSets 不可见'};
      const out={};
      for(const g of ['idle','idle2','idle9','idle10']){
        const s=PS[g];
        out[g]= s? {size:(s.size!==undefined?s.size:(s.length||0)),
                    has352:s.has? s.has('Param352') : (Array.isArray(s)?s.includes('Param352'):null),
                    has91: s.has? s.has('Param91') : null,
                    has97: s.has? s.has('Param97') : null} : 'null';
      }
      return out;
    })()""")
    print("① paramSets 是否含 Param352")
    print("  ", json.dumps(r1, ensure_ascii=False, indent=1)[:500])

    # ② _wdvDbg
    r2 = ev("(()=>{ try{ return {dbg:window.__l2WdvDbg?window.__l2WdvDbg():'no fn'}; }catch(e){ return {err:String(e)}; } })()")
    print("\n② _writeDefaults 调试信息")
    print("  ", json.dumps(r2, ensure_ascii=False)[:400])

    # ③ 播 idle9 → idle2，逐步观察
    print("\n③ 播 idle9 → idle2，观察 Param352 与 _wdvDbg")
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle9'); }catch(e){} return true; })()")
    time.sleep(3.5)
    a1 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      return {phase:'播放idle9后', p352:g('Param352'),
              dbg:window.__l2WdvDbg?window.__l2WdvDbg():'?',
              cg:(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null};
    })()""")
    print("  ", json.dumps(a1, ensure_ascii=False))

    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle2'); }catch(e){} return true; })()")
    for t in (0.5, 1.0, 2.0, 3.5):
        time.sleep(t)
        b = ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
          return {t:%s, p352:g('Param352'), p372:g('Param372'), p345:g('Param345'),
                  dbg:window.__l2WdvDbg?window.__l2WdvDbg():'?',
                  cg:(a.stage.children[0].internalModel.motionManager.state.currentGroup)||null};
        })()""" % json.dumps(t))
        print("  ", json.dumps(b, ensure_ascii=False))

    # ④ 手动调 _writeDefaults('idle2') 看返回值
    print("\n④ 手动调 _writeDefaults('idle2')")
    r4 = ev("""(()=>{
      try{
        if(typeof _writeDefaults!=='function') return {err:'_writeDefaults 不可见'};
        const n=_writeDefaults('idle2');
        const a=l2State&&l2State.app;
        const c=a.stage.children[0].internalModel.coreModel;
        const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
        return {ret:n, p352:g('Param352'), p372:g('Param372'),
                dbg:window.__l2WdvDbg?window.__l2WdvDbg():'?'};
      }catch(e){ return {err:String(e).slice(0,120)}; }
    })()""")
    print("  ", json.dumps(r4, ensure_ascii=False))

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())