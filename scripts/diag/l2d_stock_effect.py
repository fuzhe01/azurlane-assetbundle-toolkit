# -*- coding: utf-8 -*-
"""l2d_stock_effect.py — 单变量验证：只改 Stock2，看丝袜件是否变化（只读，CDP）。

已确认的事实链（本轮）：
  · `Stock1`/`Stock2` 在所有动作里**都没有曲线** ⇒ 不被动作驱动
  · 停 ticker 后设 Stock2=1，**值能保持**（update 两次仍为 1）
  · 但 4 种 Stock 组合下，丝袜件 opacity **完全不变**
    ⇒ 若「值能改、件不变」⇒ **这两个参数不驱动这些件**（我此前把 §200 的结论用错了）

本脚本做**最小单变量实验**：
  停 ticker → 只改 Stock2（0→1）→ 读全部 842 个 drawable 的 opacity → 看**谁变了**。
  同时做反向（1→0）。
  ⇒ 直接得出「Stock2 到底驱动了哪些件」。

（这才是 §200 当初应该做的验证，我当时只看了 733 一个件。）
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
PORT = int(arg("--cdp", "10177"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_stockeff_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_stock_effect'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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
    time.sleep(2.5)
    print(f"== 模型就绪 ({SHIP})\n")

    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get(SHIP) or {}).get("parts") or {}

    SNAP = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount();
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      let parent=null;
      try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      const o=[], parts=[];
      for(let i=0;i<nd;i++){ o.push(OP(i));
        parts.push((parent&&parent[i]>=0)?String(pids[parent[i]]||''):''); }
      return {ops:o, parts:parts};
    })()"""

    def setv(param, val):
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const p=%s, v=%s;
          try{ c.setParameterValueById(p,v); }catch(e){}
          try{ const i=c.getParameterIndex(p);
               if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          const back=+c.getParameterValueById(p).toFixed(3);
          return {set:v, readback:back}; })()""" % (json.dumps(param), json.dumps(val)))
        time.sleep(0.2)
        return ev(SNAP)

    # idle 态，停 ticker
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    print("=" * 90)
    print("单变量实验：只改一个参数，列出全部 842 件的 opacity 变化")
    print("=" * 90)

    tests = [("Stock2", 0), ("Stock2", 1), ("Stock1", 0), ("Stock1", 1),
             ("Param500", 0), ("Param500", 1)]
    snaps = {}
    for p, v in tests:
        st = setv(p, v)
        key = f"{p}={v}"
        snaps[key] = (st, ev(SNAP))
        print(f"  {key:<14} 设值={st}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    # 只比较「Stock2 0 vs 1」
    print("\n" + "=" * 90)
    print("Stock2 0 → 1 的变化件（全部 842 件）")
    print("=" * 90)
    a = (snaps.get("Stock2=0") or (None, {}))[1]
    b = (snaps.get("Stock2=1") or (None, {}))[1]
    if isinstance(a, dict) and isinstance(b, dict):
        oa, ob, parts = a.get("ops") or [], b.get("ops") or [], a.get("parts") or []
        diffs = []
        for i in range(min(len(oa), len(ob))):
            if oa[i] is None or ob[i] is None:
                continue
            if abs(oa[i] - ob[i]) > 0.03:
                pn = parts[i] if i < len(parts) else ""
                diffs.append((i, pn, part_cn.get(pn, ""), oa[i], ob[i]))
        print(f"  变化 {len(diffs)} 件")
        for i, pn, cn, va, vb in diffs[:25]:
            print(f"    d{i:<5} {pn:<10} {cn[:16]:<18} {va} → {vb}")

    print("\n" + "=" * 90)
    print("Stock1 0 → 1 的变化件")
    print("=" * 90)
    a1 = (snaps.get("Stock1=0") or (None, {}))[1]
    b1 = (snaps.get("Stock1=1") or (None, {}))[1]
    if isinstance(a1, dict) and isinstance(b1, dict):
        oa, ob, parts = a1.get("ops") or [], b1.get("ops") or [], a1.get("parts") or []
        diffs = []
        for i in range(min(len(oa), len(ob))):
            if oa[i] is None or ob[i] is None:
                continue
            if abs(oa[i] - ob[i]) > 0.03:
                pn = parts[i] if i < len(parts) else ""
                diffs.append((i, pn, part_cn.get(pn, ""), oa[i], ob[i]))
        print(f"  变化 {len(diffs)} 件")
        for i, pn, cn, va, vb in diffs[:25]:
            print(f"    d{i:<5} {pn:<10} {cn[:16]:<18} {va} → {vb}")

    print("\n" + "=" * 90)
    print("Param500 0 → 1 的变化件")
    print("=" * 90)
    a5 = (snaps.get("Param500=0") or (None, {}))[1]
    b5 = (snaps.get("Param500=1") or (None, {}))[1]
    if isinstance(a5, dict) and isinstance(b5, dict):
        oa, ob, parts = a5.get("ops") or [], b5.get("ops") or [], a5.get("parts") or []
        diffs = []
        for i in range(min(len(oa), len(ob))):
            if oa[i] is None or ob[i] is None:
                continue
            if abs(oa[i] - ob[i]) > 0.03:
                pn = parts[i] if i < len(parts) else ""
                diffs.append((i, pn, part_cn.get(pn, ""), oa[i], ob[i]))
        print(f"  变化 {len(diffs)} 件")
        for i, pn, cn, va, vb in diffs[:25]:
            print(f"    d{i:<5} {pn:<10} {cn[:16]:<18} {va} → {vb}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())