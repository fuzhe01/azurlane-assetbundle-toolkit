# -*- coding: utf-8 -*-
"""diag_index_fetch_mismatch.py — 查页面 fetch 到的 index.json 与服务器是否一致（只读，CDP）。

## 现象

```
服务器 GET /gallery_v2/index.json  → ships: 170, live2d: 264
页面内 window.GALLERY.ships        → **6 条**
```

⇒ 页面拿到的不是服务器当前返回的那份。

## 可能原因

H1 浏览器磁盘缓存（`cache: 'no-store'` 没加 / 或 ASSET_VER 没变）
H2 页面读的不是 `./index.json`（另有路径）
H3 `GALLERY` 由别处构造（不是直接来自 index.json）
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

PORT = 9390
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_ifm_{PORT}")


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    # 关键：加 cache-busting 查询参数，绕开浏览器缓存
    ts = int(time.time())
    URL = f"http://127.0.0.1:8777/gallery_v2/index.html?_cb={ts}"
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--disable-application-cache", "--window-size=1400,950", URL],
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
    print("index.json 一致性检查（带 cache-busting 打开）")
    print("=" * 88)

    r = ev("""(async()=>{
      const out={};
      out.galleryShips = (window.GALLERY&&GALLERY.ships) ? GALLERY.ships.length : -1;
      out.hasGallery = !!window.GALLERY;

      /* 直接 fetch，三次：no-store / 默认 / 带时间戳 */
      const tryFetch=async(url,opts)=>{
        try{
          const r=await fetch(url,opts);
          const j=await r.json();
          return {ok:r.ok, status:r.status,
                  ships:(j.ships||[]).length,
                  live2d:(j.counts||{}).live2d};
        }catch(e){ return {err:String(e).slice(0,60)}; }
      };
      out.noStore = await tryFetch('./index.json', {cache:'no-store'});
      out.defaultOpt = await tryFetch('./index.json');
      out.withTs = await tryFetch('./index.json?_t='+Date.now(), {cache:'no-store'});

      /* 页面的 index 是从哪来的：GALLERY 的键 */
      out.galleryKeys = window.GALLERY ? Object.keys(window.GALLERY).slice(0,20) : null;
      out.galleryCounts = window.GALLERY ? (GALLERY.counts||null) : null;
      return out;
    })()""")
    print(f"  {json.dumps(r, ensure_ascii=False, indent=1)[:900]}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if isinstance(r, dict) and not r.get("err"):
        ns = r.get("noStore") or {}
        gal = r.get("galleryShips")
        print(f"  fetch(no-store) ships = {ns.get('ships')}")
        print(f"  GALLERY.ships        = {gal}")
        if ns.get("ships") == 170 and gal == 6:
            print("  🔴 **fetch 拿到 170，但 GALLERY.ships 只有 6**")
            print("     ⇒ GALLERY 不是从 index.json 直接构造的，或构造后被覆盖")
            print(f"     GALLERY 的 counts: {json.dumps(r.get('galleryCounts'), ensure_ascii=False)[:200]}")
        elif ns.get("ships") == 6:
            print("  🔴 **fetch 也只拿到 6** ⇒ 浏览器缓存顽固")
            print("     ⇒ 需要 ASSET_VER 版本戳更新，或禁用缓存")
        else:
            print(f"  ? fetch {ns.get('ships')} / GALLERY {gal}")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())