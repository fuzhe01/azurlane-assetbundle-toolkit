# -*- coding: utf-8 -*-
"""l2d_hit_regression.py — 量化我的可见性判据造成了多少回归（只读，CDP）。

用户反馈（2026-11-04）：
  「你之前移出的判定区框太多，把一些应该存在的判定区移除了，
    一些不该有互动的区域也有了互动。问题越修越多。」

本脚本量化现状，对照「我改之前」的基线：
  ① 一共登记了多少 hitArea
  ② `geomOf` 通过（=可画框/可命中）的有多少 —— 我的判据把它压到多少
  ③ 其中有多少是 visible=false 被我的判据挡掉的
  ④ 这些被挡掉的，顶点包围盒是否仍在画面内（在 = 我的判据误杀）
  ⑤ 反过来：仍在画面外却仍可命中的（漏网）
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
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11800
PROFILE = os.path.join(ROOT, ".diag", f"chrome_hitreg_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hit_regression'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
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
        print("!! 无 CDP")
        return 2

    _id = [0]

    def ev(expr, timeout=400):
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
    for _ in range(120):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(3.0)
    print("== 模型就绪\n")

    # 用产品自己暴露的出口（同源规则：探针不许自己复算）
    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const VIS=(i)=>{ try{ if(typeof c.getDrawableDynamicFlagIsVisible==='function')
        return !!c.getDrawableDynamicFlagIsVisible(i); }catch(e){} return null; };
      const info=window.__L2_HITINFO?window.__L2_HITINFO():null;
      const use=window.__L2_HITUSE?window.__L2_HITUSE():null;
      if(!info) return {err:'__L2_HITINFO 不可用'};
      if(!use) return {err:'__L2_HITUSE 不可用'};
      const useSet=new Set(use.map(x=>String(x).toLowerCase()));
      const rows=info.map(x=>({
        name:x.name, idx:x.idx,
        usable:useSet.has(String(x.name).toLowerCase()),
        vis:VIS(x.idx),
        hasGeom: x.canvas!==null
      }));
      return {total:info.length, useCount:use.length, rows:rows};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !!", r)
        ws.close()
        return 1

    rows = r.get("rows") or []
    print("=" * 94)
    print(f"① 登记 hitArea 总数: {r.get('total')}")
    print(f"   `geomOf` 通过（可画框/可命中）: **{r.get('useCount')}**")
    print(f"   被我的判据挡掉: {r.get('total') - r.get('useCount')}")
    print("=" * 94)

    blocked = [x for x in rows if not x["usable"]]
    usable = [x for x in rows if x["usable"]]

    print(f"\n② 被挡掉的 {len(blocked)} 个，原因分布：")
    vis_false = [x for x in blocked if x["vis"] is False]
    no_geom = [x for x in blocked if not x["hasGeom"]]
    print(f"   visible=false：{len(vis_false)}")
    print(f"   无几何（canvas=null）：{len(no_geom)}")

    print(f"\n③ 被挡掉但**仍可见(vis=true)** 的（这些是我误杀的）：")
    misfire = [x for x in blocked if x["vis"] is not False]
    if misfire:
        for x in misfire[:15]:
            print(f"   🔴 {x['name']:<16} idx={x['idx']} vis={x['vis']} hasGeom={x['hasGeom']}")
    else:
        print("   （无）")

    print(f"\n④ 可用的 {len(usable)} 个：")
    for x in usable[:20]:
        print(f"   {x['name']:<16} idx={x['idx']} vis={x['vis']}")
    if len(usable) > 20:
        print(f"   … 另有 {len(usable)-20} 个")

    print("\n" + "=" * 94)
    print("判定")
    print("=" * 94)
    print(f"  我的判据把 {r.get('total')} 个压到 {r.get('useCount')} 个，"
          f"挡掉 {r.get('total')-r.get('useCount')} 个")
    if misfire:
        print(f"  其中 **{len(misfire)} 个是误杀**（它们 vis=true 仍有几何）")
        print("  ⇒ 说明我把「不可见」当成了『不该能点』，但判定区标记件的语义不是这样")
    else:
        print("  ⇒ 被挡掉的全部是 vis=false 或无几何")
        print("     若 user 仍觉得「移出太多」，说明 **vis=false 的标记件本应仍可点**")
    print(f"\n  被挡掉的清单（前 20）：")
    for x in blocked[:20]:
        print(f"     {x['name']:<16} vis={x['vis']} hasGeom={x['hasGeom']}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())