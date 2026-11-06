# -*- coding: utf-8 -*-
"""diag_page_load_one.py — 单模型页面加载诊断（只读，CDP）。

现象：`run_param_probe.py` 对 aersasi_2 / aersasi_3 / aerbien_3 全部「未就绪」
（60 秒超时）。

要查：
  ① 页面是否真的打开了（URL 对不对）
  ② 控制台有没有报错
  ③ `l2State` / `l2State.app` / `stage.children[0]` 各层是否就绪
  ④ 关键资源 fetch 是否 200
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
import paths as P  # noqa: E402

MODEL = sys.argv[1] if len(sys.argv) > 1 else "aersasi_2"
PORT = 9350
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_load1_{PORT}")
BASE = "http://127.0.0.1:8777"
URL = f"{BASE}/gallery_v2/index.html?ship={MODEL}"


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=90)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("  !! 无 CDP 目标")
        return 2

    st = [0]

    def ev(expr, tmo=120):
        st[0] += 1
        ws.send(json.dumps({"id": st[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": tmo * 1000}}))
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == st[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    ex = r["exceptionDetails"]
                    detail = (ex.get("exception", {}) or {}).get("description") or \
                             ex.get("text") or ""
                    return {"err": str(detail)[:400]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    # 收集控制台错误
    st[0] += 1
    ws.send(json.dumps({"id": st[0], "method": "Log.enable", "params": {}}))

    print("=" * 84)
    print(f"单模型加载诊断: {MODEL}")
    print("=" * 84)
    for i in range(12):
        time.sleep(1)
        s = ev("""(()=>{
          const out={};
          try{ out.url = location.href; }catch(e){}
          try{ out.ready = document.readyState; }catch(e){}
          let L=null;
          try{ L = (typeof l2State!=='undefined') ? l2State : null;
               out.l2typeof = (typeof l2State);
               out.l2isNull = (L===null); }catch(e){ out.l2err=''+e; }
          out.hasApp = !!(L && L.app);
          out.kids = (out.hasApp && L.app.stage) ? L.app.stage.children.length : -1;
          out.hasIM = false;
          try{ out.hasIM = !!(out.hasApp && L.app.stage.children[0]
                && L.app.stage.children[0].internalModel); }catch(e){}
          try{ out.canvas = document.querySelectorAll('canvas').length; }catch(e){}
          return out;
        })()""")
        print(f"  {i+1:>2}s  {json.dumps(s, ensure_ascii=False)[:150]}"
              if isinstance(s, dict) else f"  {i+1}s  {s}")
        if isinstance(s, dict) and s.get("hasIM"):
            print("     ✅ 模型已就绪")
            break
    else:
        print("\n  🔴 12 秒内未就绪，继续观察 30 秒…")
        for i in range(15):
            time.sleep(2)
            s = ev("""(()=>{ try{ const a=l2State&&l2State.app;
              const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
              return {hasIM:!!(m&&m.internalModel), kids:a?a.stage.children.length:-1}; }
              catch(e){ return {err:''+e}; } })()""")
            if isinstance(s, dict) and s.get("hasIM"):
                print(f"     ✅ {(12+i*2+2)}s 时就绪")
                break
        else:
            print("     🔴 42 秒仍未就绪")

    # 资源可达性
    print("\n  关键资源（页内 fetch，相对路径）:")
    r = ev("""(async()=>{
      const urls=['./l2d_runtime_meta.json','./costume_params.json',
                  '../Live2D/%s/%s.model3.json'];
      const out={};
      for(const u of urls){
        try{ const rr=await fetch(u,{cache:'no-store'});
          out[u]=rr.ok?('OK '+rr.status):('FAIL '+rr.status); }
        catch(e){ out[u]='ERR '+String(e).slice(0,40); }
      }
      return out;
    })()""" % (MODEL, MODEL), tmo=60)
    print(f"    {json.dumps(r, ensure_ascii=False, indent=1)[:400]}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())