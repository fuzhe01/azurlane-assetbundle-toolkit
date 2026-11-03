# -*- coding: utf-8 -*-
"""diag_ship_param_trace.py — 追踪 ?ship= 为什么仍然落空（只读，CDP）。

## 现状

服务器返回的 index.json 已是新的（170 ships / 264 live2d），
但 `?ship=aersasi_2` 页面仍 `l2State = null`。

## 要查

① `window.GALLERY` 是否真的载入了新索引（ships 数）
② `GALLERY.ships` 里有没有 `aersasi` 这条船、它的 skins 有没有 `aersasi_2`
③ IIFE 的匹配逻辑：
```js
s = GALLERY.ships.find(x => x.id === sp)          // sp='aersasi_2' → 找不到
else for(sh of GALLERY.ships){ k = sh.skins.find(z=>z.key===sp) }  // 再按 skin key
```
④ 若 `skins` 数组里的对象没有 `key` 字段（或字段名不同），第二段也找不到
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

PORT = 9380
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_spt_{PORT}")
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=aersasi_2"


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
                    d = (ex.get("exception", {}) or {}).get("description") or ex.get("text") or ""
                    return {"err": str(d)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    time.sleep(4)
    print("=" * 88)
    print("?ship=aersasi_2 追踪")
    print("=" * 88)

    r = ev("""(()=>{
      const G = window.GALLERY;
      if(!G) return {err:'GALLERY 不存在'};
      const ships = G.ships||[];
      const out = {shipCount: ships.length};

      /* ① 按船 id 找 'aersasi_2' */
      out.byId = ships.find(x=>x.id==='aersasi_2') ? 'found' : 'not-found';

      /* ② 按 skin key 找 */
      let found=null;
      for(const sh of ships){
        const k=(sh.skins||[]).find(z=>z.key==='aersasi_2');
        if(k){ found={shipId:sh.id, skinKeys:(sh.skins||[]).map(z=>z.key)}; break; }
      }
      out.bySkinKey = found;
      out.hasAersasiShip = ships.some(x=>x.id==='aersasi');

      /* ③ 若找到 aersasi 船，看它 skins 的字段名 */
      const sh = ships.find(x=>x.id==='aersasi');
      if(sh){
        out.aersasi = {
          id: sh.id,
          skinCount: (sh.skins||[]).length,
          firstSkinKeys: Object.keys((sh.skins||[])[0]||{}),
          firstSkin: JSON.stringify((sh.skins||[])[0]||{}).slice(0,200),
          live2dSkins: sh.live2dSkins
        };
      }
      return out;
    })()""")
    print(f"  {json.dumps(r, ensure_ascii=False, indent=1)[:700]}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if not isinstance(r, dict) or r.get("err"):
        print(f"  {r}")
    else:
        if r.get("byId") == "not-found" and not r.get("bySkinKey"):
            print("  🔴 两段匹配都失败 ⇒ ?ship= 落空")
            a = r.get("aersasi")
            if a:
                print(f"      aersasi 船的 skins 字段: {a.get('firstSkinKeys')}")
                print(f"      第一个 skin: {a.get('firstSkin')}")
                print(f"      live2dSkins: {a.get('live2dSkins')}")
                print("      ⇒ 若 skins 里的对象没有 'key' 字段，第二段匹配必然失败")
        elif r.get("bySkinKey"):
            print(f"  ✅ 按 skin key 能找到: {json.dumps(r.get('bySkinKey'), ensure_ascii=False)[:200]}")
            print("     ⇒ 若页面仍没加载，问题在 openShip/setSkin 之后")
        elif r.get("byId") == "found":
            print("  ✅ 按船 id 找到")
        elif r.get("hasAersasiShip"):
            print("  ⚠️ 有 aersasi 船但 skin key 不在其中")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())