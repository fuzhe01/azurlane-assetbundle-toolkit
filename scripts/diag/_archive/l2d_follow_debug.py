# -*- coding: utf-8 -*-
"""l2d_follow_debug.py — 查 COSTUME_FOLLOW 为何没生效（只读，CDP）。"""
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
PORT = int(arg("--cdp", "10111"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_followdbg_{PORT}")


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

    r = ev("""(()=>{
      const out={};
      out.pinsByModel = (typeof window.__costumePinsByModel!=='undefined')
        ? Object.keys(window.__costumePinsByModel||{}) : 'undefined';
      const pm=(window.__costumePinsByModel||{})[%s];
      out.pins = pm ? Object.assign({},pm) : 'null';
      out.pinsIsNull = (pm===undefined||pm===null);
      out.pinsIsEmpty = pm ? (Object.keys(pm).length===0) : 'n/a';
      out.hasFollow = (typeof COSTUME_FOLLOW!=='undefined');
      out.follow = (typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW[%s]||{}):'undefined';
      out.hasLink = (typeof COSTUME_LINK!=='undefined');
      out.link = (typeof COSTUME_LINK!=='undefined')?(COSTUME_LINK[%s]||{}):'undefined';
      return out;
    })()""" % (json.dumps(SHIP), json.dumps(SHIP), json.dumps(SHIP)))
    print("① 配置状态:")
    print("   ", json.dumps(r, ensure_ascii=False, indent=1)[:600])

    # 播 touch_drag1 看 Param500
    ev("(()=>{ try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){} return true; })()")
    time.sleep(1.6)
    r2 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const g=(p)=>{ try{ return +c.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const im=a.stage.children[0].internalModel;
      return {cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null,
              Param500:g('Param500'), Param506:g('Param506'),
              Stock2:g('Stock2'), Stock1:g('Stock1')};
    })()""")
    print("\n② 播 touch_drag1 后:")
    print("   ", json.dumps(r2, ensure_ascii=False))

    # 手动跑一次 follow 逻辑
    r3 = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const pm=(window.__costumePinsByModel||{})[%s];
      const fl=(typeof COSTUME_FOLLOW!=='undefined')?(COSTUME_FOLLOW[%s]||{}):{};
      const log=[];
      if(!pm){ log.push('pins 为 null ⇒ stateTick 里的 if(cs) 不执行 ⇒ follow 从不运行'); }
      else {
        log.push('pins 存在, keys='+Object.keys(pm).join(','));
        for(const sub in fl){
          const src=fl[sub];
          try{ const sv=+c.getParameterValueById(src);
            log.push('follow '+sub+' <= '+src+' = '+sv);
          }catch(e){ log.push('follow 读 '+src+' 失败'); }
        }
      }
      return {log:log, follow:fl};
    })()""" % (json.dumps(SHIP), json.dumps(SHIP)))
    print("\n③ follow 逻辑诊断:")
    for L in (r3.get("log") or []):
        print(f"   {L}")

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    pins = r.get("pins")
    if isinstance(pins, dict):
        print(f"  pins 存在, {len(pins)} 个键: {list(pins)}")
        if len(pins) == 0:
            print(f"  ❌ **pins 是空对象** ⇒ `if(cs)` 为真但循环不执行")
            print(f"     ⇒ follow 写进 cs 后，下面的 `for(const k in cs)` 才会写参数")
            print(f"     ⇒ 逻辑上应该能跑，需看实际时机")
    else:
        print(f"  ❌ pins 为 null ⇒ **`if(cs)` 不成立 ⇒ COSTUME_FOLLOW 从不执行**")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())