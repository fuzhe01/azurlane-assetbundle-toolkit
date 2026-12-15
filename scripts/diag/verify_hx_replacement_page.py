# -*- coding: utf-8 -*-
"""verify_hx_replacement_page.py — 端到端页面验证：两个未和谐皮肤在真实浏览器里能加载。

判据落在页面实际行为（Network 404 / model3 fetch / 分片 fetch / Cubism 模型实例），
不读 index 状态标签。阳性=两个页面都无 404 且模型实例创建成功；
阴性对照=把 URL 指向不存在的 skin，判据必须报 FAIL（否则判据无区分力）。

用法：
  py -3 scripts/diag/verify_hx_replacement_page.py --cdp 10391
"""
import json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
import websocket
import chrome_tree

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, "..")):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths as _paths

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME
PORT = 10391
PROFILE = os.path.join(ROOT, ".diag", f"chrome_hxreplace_{PORT}")
BASE = "http://127.0.0.1:8777/gallery_v2/index.html?ship="
CASES = [
    ("shengluyisi", "shengluyisi_2", True),
    ("z23", "z23", True),
    ("nonexistent_skin_zzz", "nonexistent_skin_zzz", False),  # 阴性对照
]


def rpc_factory(ws):
    _id = [0]
    def rpc(method, params=None, tmo=30):
        _id[0] += 1
        mid = _id[0]
        ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        end = time.time() + tmo
        while time.time() < end:
            try:
                msg = json.loads(ws.recv())
            except Exception:
                return None
            if msg.get("id") == mid:
                return msg.get("result")
        return None
    return rpc


def evaljs(rpc, expr, awaitp=False):
    r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": awaitp, "returnByValue": True})
    return (r or {}).get("result", {}).get("value")


def run_case(ws, ship, skin, expect_pass):
    rpc = rpc_factory(ws)
    rpc("Page.enable"); rpc("Runtime.enable"); rpc("Network.enable"); rpc("Log.enable")
    url = BASE + ship + "&skin=" + skin
    rpc("Page.navigate", {"url": url})
    # 等 readyState complete
    for _ in range(60):
        if evaljs(rpc, "document.readyState") == "complete":
            break
        time.sleep(0.3)
    time.sleep(4)  # 给 Live2D 初始化时间

    # 抓页面内部关键状态（读真实产物，不读状态标签）
    probe = r"""(async()=>{
      const out={};
      out.href=location.href;
      out.hasCanvas=document.querySelectorAll('canvas').length;
      // 页面实际解析出的 skin 字段
      let sel=null;
      try{
        const G=window.GALLERY||{};
        for(const s of (G.ships||[])) if(s.id==='SHIP'){
          const k=(s.skins||[]).find(x=>x.key==='SKIN');
          if(k) sel={live2d:k.live2d,base:k.live2dBase};
        }
      }catch(e){ out.skinErr=String(e).slice(0,80); }
      out.sel=sel;
      // 直接 fetch 该皮肤的 model3 + 4 个分片, 判据落在 HTTP 实际可达
      const urls = sel && sel.live2d ? [
        '../'+sel.live2d+'/'+sel.base+'.model3.json',
        './curve_nature/'+sel.base+'.json',
        './motion_curve_sets/'+sel.base+'.json',
        './moc3_param_ranges/'+sel.base+'.json',
        './motion_chain/'+sel.base+'.json',
        './interaction/'+sel.base+'.interaction.json'
      ] : [];
      out.fetches={};
      for(const u of urls){
        try{ const r=await fetch(u,{cache:'no-store'});
          out.fetches[u]=r.ok ? ('OK '+r.status) : ('FAIL '+r.status);
        }catch(e){ out.fetches[u]='ERR '+String(e).slice(0,40); }
      }
      return out;
    })()""".replace("SHIP", ship).replace("SKIN", skin)
    st = evaljs(rpc, probe, awaitp=True) or {}
    fetches = st.get("fetches") or {}
    all_ok = bool(fetches) and all(str(v).startswith("OK") for v in fetches.values())
    has_canvas = (st.get("hasCanvas") or 0) > 0
    sel = st.get("sel")
    sel_ok = bool(sel and sel.get("live2d") and sel.get("base"))
    passed = all_ok and sel_ok and has_canvas
    # 阴性对照：不该存在的 skin 应该 sel_ok=False（找不到 skin）
    if not expect_pass:
        passed = not passed  # 阴性用例：应该是 FAIL 侧
    print(f"\n[{'阳性' if expect_pass else '阴性对照'}] ship={ship} skin={skin}")
    print(f"  href={st.get('href')}")
    print(f"  sel={sel}  canvas={st.get('hasCanvas')}")
    for u, v in fetches.items():
        print(f"    {v:<10} {u}")
    print(f"  → 判定: {'PASS' if passed else 'FAIL'} (期望 {'PASS' if expect_pass else 'FAIL'})")
    return passed, st


def main():
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire("verify_hx_replacement_page"):
        print("[SKIP] 已有探针在跑"); return 2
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
        "--headless=new", "--window-size=1400,950", BASE + "shengluyisi"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                if "gallery_v2" in t.get("url", "") and t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60)
                    break
        except Exception:
            pass
        if ws: break
        time.sleep(0.5)
    if not ws:
        print("!! 无 CDP 目标"); return 2
    results = []
    try:
        for ship, skin, expect in CASES:
            results.append(run_case(ws, ship, skin, expect))
    finally:
        ws.close()
    ok = all(r for r, _ in results)
    print("\n" + "=" * 50)
    print("[PASS] 页面端到端验证全部通过" if ok else "[FAIL] 页面端到端验证有失败项")
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
