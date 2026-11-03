# -*- coding: utf-8 -*-
"""diag_gallery_ships.py — 查 GALLERY.ships 的覆盖与 ?ship= 匹配能力（只读，CDP）。

## 已定位

`?ship=<参数>` 的 IIFE（index.html L6347-6375）：
```js
s = (GALLERY.ships||[]).find(x => x.id === sp)      // 先按船 id
if(!s){ for(...) { const k = sh.skins.find(z=>z.key===sp); ... } }  // 再按皮肤 key
if(!s) return;                                      // ★ 静默退出
```

`GALLERY.ships` 只有 **6 条**（index.json 的 `counts.ships=6`）。

⇒ `?ship=aersasi_2`：
  · `x.id === 'aersasi_2'` 找不到（id 是归一化基名如 `aersasi`）
  · 再找 `sh.skins[].key === 'aersasi_2'` —— **需要该船在 ships 列表里，且 skin 已建**

⇒ 若 `aersasi` 这条船压根不在 ships 里，就永远落空。

## 本脚本查

① `GALLERY.ships` 有多少条、id 都是什么
② 有没有 `aersasi`（基名）
③ 有多少 skin 的 key 是 `xxx_N` 形式
④ 用 `?ship=ougen_8`（已知能用）对比 `?ship=aersasi_2`（不能用）的差异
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

PORT = 9370
PROFILE = os.path.join(P.ROOT, ".diag", f"cdp_gal_{PORT}")
URL = "http://127.0.0.1:8777/gallery_v2/index.html"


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

    time.sleep(3)
    r = ev("""(()=>{
      const G = window.GALLERY || null;
      if(!G) return {err:'GALLERY 不存在'};
      const ships = G.ships || [];
      const out = {shipCount: ships.length,
                   ids: ships.map(s=>s.id),
                   skinKeyCount: 0,
                   skinSample: [],
                   live2dSkinCount: 0,
                   live2dKeys: []};
      for(const s of ships){
        for(const k of (s.skins||[])){
          out.skinKeyCount++;
          if(out.skinSample.length<12) out.skinSample.push(k.key);
          if(k.live2d || k.live2dBase){
            out.live2dSkinCount++;
            if(out.live2dKeys.length<20) out.live2dKeys.push(k.key);
          }
        }
      }
      out.hasAersasi = ships.some(s=>s.id==='aersasi');
      out.hasAersasi2Skin = ships.some(s=>(s.skins||[]).some(k=>k.key==='aersasi_2'));
      return out;
    })()""")
    print("=" * 88)
    print("GALLERY.ships 覆盖")
    print("=" * 88)
    if isinstance(r, dict) and not r.get("err"):
        print(f"  ships 数: {r.get('shipCount')}")
        print(f"  ids: {r.get('ids')}")
        print(f"  skin 总数: {r.get('skinKeyCount')}")
        print(f"  skin 样本: {json.dumps(r.get('skinSample'), ensure_ascii=False)}")
        print(f"  有 live2d 的 skin: {r.get('live2dSkinCount')}")
        print(f"  live2d keys: {json.dumps(r.get('live2dKeys'), ensure_ascii=False)}")
        print(f"\n  hasAersasi(基名): {r.get('hasAersasi')}")
        print(f"  hasAersasi2Skin: {r.get('hasAersasi2Skin')}")
    else:
        print(f"  {r}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if isinstance(r, dict) and r.get("shipCount") == 6:
        print(f"  🔴 **GALLERY 只有 6 条船** ⇒ 261 个模型无法用 ?ship= 打开")
        print(f"     ⇒ 这是 param_drawables 探针跑不通的直接原因")
        print(f"     ⇒ 也意味着：**用户在页面上根本看不到这 261 个模型**")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())