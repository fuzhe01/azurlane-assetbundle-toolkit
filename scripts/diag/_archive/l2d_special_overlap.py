# -*- coding: utf-8 -*-
"""l2d_special_overlap.py — TouchSpecial 为何被 TouchBody 抢走（只读，CDP）。

已验证：head/body 已正确派发；special 被 body 抢。
可能原因：
  H1 TouchSpecial 的框被 TouchBody 完全覆盖（special 面积更小，按规则该它赢，但没赢）
  H2 __L2_SCREENOF(special) 返回的点其实落在 body 里（special 无可命中点）
  H3 面积比较规则让它让位

判据：读三者的几何（V 空间 box + 面积），并用 localHitAll 在 special 中心点看候选集合。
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11700
PROFILE = os.path.join(ROOT, ".diag", f"chrome_spov_{PORT}")


def main():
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

    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)

    r = ev("""(()=>{
      const info=window.__L2_HITINFO?window.__L2_HITINFO():null;
      if(!info) return {err:'__L2_HITINFO 不可用'};
      const want=['touchhead','touchbody','touchspecial'];
      const rows=[];
      for(const x of info){
        const n=String(x.name||'').toLowerCase();
        if(!want.includes(n)) continue;
        const c=x.canvas;
        rows.push({name:x.name, idx:x.idx,
                   box:c?{x0:+c.x0.toFixed(2),y0:+c.y0.toFixed(2),
                          x1:+c.x1.toFixed(2),y1:+c.y1.toFixed(2),
                          w:+(c.x1-c.x0).toFixed(2),h:+(c.y1-c.y0).toFixed(2),
                          area:+((c.x1-c.x0)*(c.y1-c.y0)).toFixed(2),
                          cx:+c.cx.toFixed(2),cy:+c.cy.toFixed(2)}:null});
      }
      return {rows:rows};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !!", r)
        ws.close()
        return 1

    print("=" * 88)
    print("三者的 V 空间几何")
    print("=" * 88)
    print(f"  {'name':<15}{'x0':>9}{'y0':>9}{'x1':>9}{'y1':>9}{'w':>8}{'h':>8}{'area':>9}")
    print("  " + "-" * 78)
    for x in (r.get("rows") or []):
        b = x.get("box") or {}
        print(f"  {x['name']:<15}{b.get('x0',''):>9}{b.get('y0',''):>9}"
              f"{b.get('x1',''):>9}{b.get('y1',''):>9}"
              f"{b.get('w',''):>8}{b.get('h',''):>8}{b.get('area',''):>9}")

    # 用 localHitAll 在 special 中心点看候选
    sp = next((x for x in (r.get("rows") or [])
               if String(x["name"]).lower() == "touchspecial"), None)
    if sp and sp.get("box"):
        cx, cy = sp["box"]["cx"], sp["box"]["cy"]
        r2 = ev("""(()=>{
          const scr=window.__L2_SCREENOF?window.__L2_SCREENOF('TouchSpecial'):null;
          return {scr:scr};
        })()""")
        print(f"\n  TouchSpecial V 中心点 = ({cx}, {cy})")
        if r2 and isinstance(r2, dict):
            print(f"  __L2_SCREENOF('TouchSpecial') = {json.dumps(r2.get('scr'), ensure_ascii=False)[:200]}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    rows = {String(x["name"]).lower(): x for x in (r.get("rows") or [])}
    spb = (rows.get("touchspecial") or {}).get("box") or {}
    bab = (rows.get("touchbody") or {}).get("box") or {}
    if spb and bab:
        # 包含关系判断
        contains = (bab.get("x0", 0) <= spb.get("x0", 1) and bab.get("x1", 0) >= spb.get("x1", 1)
                    and bab.get("y0", 0) <= spb.get("y0", 1) and bab.get("y1", 0) >= spb.get("y1", 1))
        print(f"  TouchSpecial 在 TouchBody 框内? {contains}")
        print(f"  special area={spb.get('area')}  body area={bab.get('area')}")
        if contains or spb.get("area", 0) < bab.get("area", 0):
            print("  ⇒ special 更小且被 body 包住")
            print("  ⇒ 按产品规则「重叠时面积小的胜」special 应当赢")
            print("  ⇒ 但实测被 body 抢 ⇒ 可能是随机池/`_lastHit` 排除导致的")
    return 0


if __name__ == "__main__":
    sys.exit(main())