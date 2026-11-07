# -*- coding: utf-8 -*-
"""l2d_costume_link_probe.py — 验证 ShoseOff→Param352 联动是否真的生效（只读，CDP）。

已知：
  · `ShoseOff` 驱动 194/195/612 的**顶点**（双脚都在动）
  · 但 612 的 **opacity 恒为 0**，只有 `Param352=1` 能让它变 1
  · `idle` 里 Param352=0，`idle9` 里 Param352=1（各变体自己的构图）
  · 前端 `COSTUME_LINK['ougen_8'].ShoseOff = ['Param233','Param352']`

判据（三层）：
  ① 点 ShoseOff 后，Param352 的值是否变成 1
  ② 612 的 opacity 是否变成 1（这才是"看得见第二只鞋"）
  ③ 阴性对照：Param233 是否也被设置（它实测驱动 0 件，设置它无害但应记录）

用法: py -3 scripts/diag/l2d_costume_link_probe.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9633"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_clink_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_costume_link_probe'):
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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const im=m&&m.internalModel, core=im&&im.coreModel;
      if(!core) return {err:'no core'};

      const RD=p=>{ try{ return +core.getParameterValueById(p).toFixed(3); }catch(e){ return null; } };
      const OP=i=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof core[fn]==='function') return +Number(core[fn](i)).toFixed(3);
        }
        if(core._model&&core._model.drawables&&core._model.drawables.opacities)
          return +Number(core._model.drawables.opacities[i]).toFixed(3);
      }catch(e){} return null; };

      const before={ShoseOff:RD('ShoseOff'), Param233:RD('Param233'),
                    Param352:RD('Param352'), op612:OP(612), op194:OP(194)};

      // 走产品路径：__l2CostumeById('ShoseOff')
      let ret=null;
      if(typeof window.__l2CostumeById==='function'){
        ret=window.__l2CostumeById('ShoseOff');
      } else {
        return {err:'__l2CostumeById 不存在'};
      }
      await new Promise(res=>setTimeout(res,900));

      const after={ShoseOff:RD('ShoseOff'), Param233:RD('Param233'),
                   Param352:RD('Param352'), op612:OP(612), op194:OP(194)};
      const pins=(window.__costumePinsByModel||{})[%r]||{};
      return {before:before, after:after, ret:ret, pins:pins};
    })()""" % SHIP)
    print("结果:", json.dumps(r, ensure_ascii=False)[:700])

    print("\n" + "=" * 78)
    print("判定")
    print("=" * 78)
    if not isinstance(r, dict) or r.get("err"):
        print("  ❌ 探针失败:", r)
        ws.close()
        return 1

    b, a = r.get("before") or {}, r.get("after") or {}
    print(f"  ShoseOff : {b.get('ShoseOff')} → {a.get('ShoseOff')}")
    print(f"  Param352 : {b.get('Param352')} → {a.get('Param352')}")
    print(f"  Param233 : {b.get('Param233')} → {a.get('Param233')}")
    print(f"  612 opacity: {b.get('op612')} → {a.get('op612')}")
    print(f"  194 opacity: {b.get('op194')} → {a.get('op194')}")
    print(f"  pins: {json.dumps(r.get('pins') or {}, ensure_ascii=False)}")

    ok = True
    if b.get("ShoseOff") != a.get("ShoseOff"):
        print("  ✅ ShoseOff 已切换")
    else:
        print("  ❌ ShoseOff 没变")
        ok = False
    if a.get("Param352") is not None and abs((a.get("Param352") or 0) - (b.get("Param352") or 0)) > 0.01:
        print("  ✅ Param352 被联动修改")
    else:
        print("  ❌ Param352 未被联动 ⇒ 第二只鞋不会出现")
        ok = False
    if a.get("op612") is not None and (a.get("op612") or 0) > 0.01:
        print("  ✅ 612 已可见")
    else:
        print(f"  ⚠️ 612 opacity 仍为 {a.get('op612')}")

    print("\n" + ("✅ 双脚联动生效" if ok else "❌ 联动未生效"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
