# -*- coding: utf-8 -*-
"""diag_why_null_l2state.py — 查为什么 l2State 恒为 null（只读，CDP）。

## 现象

`aersasi_2` 页面：
```
location.href   = .../gallery_v2/index.html?ship=aersasi_2   ✅
document.ready  = complete                                   ✅
l2State 的 typeof = "object"    （变量已声明）
l2State 的值     = **null**      （42 秒都没被赋值）
资源 fetch      = l2d_runtime_meta / costume_params / model3 全部 200
```

⇒ **页面在「取模型 → 渲染」这段静默失败**，没有抛错到控制台。

## 要查的

① 控制台是否有未捕获异常（Log.enable + Runtime.exceptionThrown）
② `renderLive2D` 是否被调用、是否进了 catch
③ 页面的模型选择逻辑用了什么数据（`l2d_runtime_meta` 里有没有 aersasi_2）
④ `sk.live2dBase` / `sk.key` 是否正确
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
PORT = 9360
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_null_{PORT}")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"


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
        print("  !! 无 CDP")
        return 2

    st = [0]

    def send(method, params=None, session=None):
        st[0] += 1
        d = {"id": st[0], "method": method, "params": params or {}}
        if session:
            d["sessionId"] = session
        ws.send(json.dumps(d))
        return st[0]

    def ev(expr, tmo=60):
        mid = send("Runtime.evaluate",
                   {"expression": expr, "awaitPromise": True,
                    "returnByValue": True, "timeout": tmo * 1000})
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == mid:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    ex = r["exceptionDetails"]
                    d = (ex.get("exception", {}) or {}).get("description") or ex.get("text") or ""
                    return {"err": str(d)[:400]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    # 开日志与异常捕获
    send("Runtime.enable")
    send("Log.enable")
    time.sleep(3)

    print("=" * 88)
    print(f"为什么 l2State 恒为 null: {MODEL}")
    print("=" * 88)

    # 抓控制台消息（非阻塞式：读若干条）
    errors = []
    ws.settimeout(1.0)
    for _ in range(40):
        try:
            m = json.loads(ws.recv())
        except Exception:
            break
        meth = m.get("method")
        if meth in ("Log.entryAdded", "Runtime.exceptionThrown"):
            p = m.get("params", {})
            e = p.get("entry") or p.get("exceptionDetails") or {}
            txt = (e.get("text")
                   or (e.get("exception", {}) or {}).get("description")
                   or (e.get("exception", {}) or {}).get("value")
                   or "")
            if txt:
                errors.append(f"[{meth}] {str(txt)[:200]}")
    ws.settimeout(60)

    print(f"\n① 控制台错误 {len(errors)} 条:")
    for e in errors[:12]:
        print(f"   {e}")

    print("\n② 关键变量状态:")
    r = ev("""(()=>{
      const out={};
      try{ out.href = location.href; }catch(e){}
      try{ out.l2StateIsNull = (l2State===null); }catch(e){ out.l2StateErr=''+e; }
      /* 页面里 sk / L2M / renderLive2D 等 */
      try{ out.hasRenderLive2D = (typeof renderLive2D==='function'); }catch(e){ out.rlErr=''+e; }
      try{ out.hasL2M = (typeof L2M!=='undefined' && !!L2M); }catch(e){}
      try{ out.hasMetaPromise = (typeof _l2dMetaP!=='undefined'); }catch(e){}
      /* canvas 是否存在 */
      try{ out.canvas = document.querySelectorAll('canvas').length; }catch(e){}
      /* 页面上的 Live2D 容器 */
      try{
        const el=document.getElementById('l2wrap');
        out.l2wrap = el ? {exists:true, w:el.clientWidth, h:el.clientHeight,
                           children:el.children.length} : {exists:false};
      }catch(e){}
      return out;
    })()""")
    print(f"   {json.dumps(r, ensure_ascii=False, indent=1)[:500]}")

    print("\n③ 手动调 renderLive2D 看报什么错:")
    r2 = ev("""(async()=>{
      try{
        if(typeof renderLive2D!=='function') return {err:'renderLive2D 不存在'};
        /* 尝试用页面自己的 sk 变量 */
        let sk=null;
        try{ sk = (typeof sk!=='undefined') ? sk : null; }catch(e){}
        if(!sk){
          /* 找全局里的 sk */
          for(const k of Object.keys(window)){
            if(k==='sk'||/^sk$/.test(k)) { sk=window[k]; break; }
          }
        }
        return {skFound:!!sk, sk: sk? JSON.stringify(sk).slice(0,200):null};
      }catch(e){ return {err:String(e).slice(0,200)}; }
    })()""", tmo=60)
    print(f"   {json.dumps(r2, ensure_ascii=False)[:400]}")

    print("\n④ 页面的模型选择数据（l2d_runtime_meta 里有该模型吗）:")
    r3 = ev("""(async()=>{
      try{
        const meta = await loadL2dMeta();
        const has = !!meta[%s];
        const keys = Object.keys(meta).length;
        return {metaKeys:keys, hasThisModel:has,
                sampleKeys:Object.keys(meta).slice(0,5)};
      }catch(e){ return {err:String(e).slice(0,150)}; }
    })()""" % json.dumps(MODEL), tmo=60)
    print(f"   {json.dumps(r3, ensure_ascii=False)[:400]}")

    print("\n⑤ index.json 里有没有这个模型:")
    r4 = ev("""(async()=>{
      try{
        const r = await fetch('./index.json',{cache:'no-store'});
        const j = await r.json();
        const ships = (j.ships||[]);
        const n = ships.length;
        const hit = ships.find(s=>String(s.key||s.id||'')===%s);
        return {count:n, hit: hit? JSON.stringify(hit).slice(0,200) : null};
      }catch(e){ return {err:String(e).slice(0,150)}; }
    })()""" % json.dumps(MODEL), tmo=60)
    print(f"   {json.dumps(r4, ensure_ascii=False)[:400]}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())