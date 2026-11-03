# -*- coding: utf-8 -*-
"""l2d_costume_struct_debug.py — 查页面运行时 COSTUME 的真实结构（只读，CDP）。

断点追查：
  · `costume_params.json` 里 `ougen_8` 有 13 条（含 Stock1/Stock2/ShoseOff）✅
  · 但验收脚本实测 `COSTUME` 的 keys = `['0'..'12']` ⇒ 不是模型 key ⇒ 取不到
  · 而 `COSTUME` 在源码是 `Object.defineProperty(window,'COSTUME',{get:()=>COSTUME})`
    ⇒ 要查页面模块内的 `COSTUME` 变量到底是什么

本脚本读：
  ① `window.COSTUME` 的类型、keys、`COSTUME['ougen_8']`
  ② `loadCostumeMap()` 的返回（它做了什么）
  ③ `costumeBoxes()` 为什么只有 8 项（缺 Stock1/Stock2/ShoseOff）
  ④ `PARAM_DRAWABLES['ougen_8']` 里有没有 Stock1/Stock2/ShoseOff 的几何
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
PORT = int(arg("--cdp", "10243"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_cstruct_{PORT}")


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
    time.sleep(4.0)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const out={};

      /* ① window.COSTUME 直接形态 */
      let C=null;
      try{ C=window.COSTUME; }catch(e){ out.costErr=String(e).slice(0,120); }
      if(C){
        out.costType = Array.isArray(C)?'array':(typeof C);
        out.costKeys = (typeof C==='object')?Object.keys(C).slice(0,20):null;
        out.costKeyCount = (typeof C==='object')?Object.keys(C).length:null;
        /* 直接取 ougen_8 */
        const sub=C[%s];
        out.costSubType = Array.isArray(sub)?'array':(typeof sub);
        out.costSubLen = Array.isArray(sub)?sub.length:null;
        out.costSubIds = Array.isArray(sub)?sub.map(x=>x&&x.id):null;
      } else out.COSTUME='null/undefined';

      /* ② loadCostumeMap 的返回 */
      try{
        if(typeof loadCostumeMap==='function'){
          const m=await loadCostumeMap();
          out.loadType = Array.isArray(m)?'array':(typeof m);
          out.loadKeys = m?Object.keys(m).slice(0,15):null;
          out.loadKeyCount = m?Object.keys(m).length:null;
          const sub=m&&m[%s];
          out.loadSubLen = Array.isArray(sub)?sub.length:null;
          out.loadSubIds = Array.isArray(sub)?sub.map(x=>x&&x.id):null;
        } else out.loadCostumeMap='不可用';
      }catch(e){ out.loadErr=String(e).slice(0,150); }

      /* ③ costumeBoxes 缺项 */
      try{
        const b=window.__costumeBoxes?window.__costumeBoxes():null;
        if(b){ out.boxCount=b.length;
          out.boxIds=b.map(x=>x&&x.id);
          out.boxHasStock=b.map(x=>x&&x.id).filter(x=>['Stock1','Stock2','ShoseOff'].includes(x));
        } else out.boxes='不可用';
      }catch(e){ out.boxErr=String(e).slice(0,150); }

      /* ④ PARAM_DRAWABLES */
      try{
        const pd=window.PARAM_DRAWABLES||null;
        if(pd){ out.pdKeys=Object.keys(pd).slice(0,10);
        } else out.PARAM_DRAWABLES='不可见(模块内)';
      }catch(e){ out.pdErr=String(e).slice(0,120); }

      return out;
    })()""" % (json.dumps(SHIP), json.dumps(SHIP)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("① window.COSTUME")
    print("=" * 90)
    print(f"  类型: {r.get('costType')}  keys 数: {r.get('costKeyCount')}")
    print(f"  keys: {r.get('costKeys')}")
    print(f"  COSTUME['{SHIP}']: 类型={r.get('costSubType')} 长度={r.get('costSubLen')}")
    print(f"  ids: {r.get('costSubIds')}")
    if r.get("costErr"):
        print(f"  ERR: {r['costErr']}")

    print("\n" + "=" * 90)
    print("② loadCostumeMap() 返回")
    print("=" * 90)
    print(f"  类型: {r.get('loadType')}  keys 数: {r.get('loadKeyCount')}")
    print(f"  keys: {r.get('loadKeys')}")
    print(f"  [{SHIP}]: 长度={r.get('loadSubLen')}")
    print(f"  ids: {r.get('loadSubIds')}")
    if r.get("loadErr"):
        print(f"  ERR: {r['loadErr']}")

    print("\n" + "=" * 90)
    print("③ costumeBoxes()")
    print("=" * 90)
    print(f"  总数: {r.get('boxCount')}   ids: {r.get('boxIds')}")
    print(f"  丝袜三项: {r.get('boxHasStock')}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    if isinstance(r.get("costSubLen"), int) and r.get("costSubLen") > 0:
        print(f"  ✅ COSTUME['{SHIP}'] 有 {r['costSubLen']} 条 ⇒ 结构正常")
        print(f"     ⇒ 验收脚本地 173 行 `rows.map(r=>r.id)` 本应拿到 {r['costSubLen']} 个 id")
        print(f"     ⇒ 但实测 nIds=0 ⇒ **验收脚本取的不是同一个 COSTUME**")
        print(f"       （它可能在自己注入的上下文里读，拿了另一个变量）")
    elif r.get("costSubLen") == 0 or r.get("costSubLen") is None:
        print(f"  🔴 COSTUME['{SHIP}'] 拿不到 ⇒ 结构坏了")
        if r.get("loadSubLen"):
            print(f"     但 loadCostumeMap() 能拿到 {r['loadSubLen']} 条 ⇒ 加载没问题，是赋值/暴露坏了")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())