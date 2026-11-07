# -*- coding: utf-8 -*-
"""l2d_page_load_probe.py — 诊断画廊页面为何 JS 未启动（只读，CDP）。"""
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

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 10333
PROFILE = os.path.join(ROOT, ".diag", f"chrome_pageload_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_page_load_probe'):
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
    for _ in range(60):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")):
                # ⚠️ 必须按 URL 过滤：Edge 会另开一个扩展后台页
                #   (chrome-extension://.../_generated_background_page.html)，
                #   它的 webSocketDebuggerUrl 同样存在，连错就拿到空页面。
                if "gallery_v2" not in t.get("url", ""):
                    continue
                if t.get("webSocketDebuggerUrl"):
                    ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=60)
                    break
        except Exception:
            pass
        if ws:
            break
        time.sleep(0.5)
    if not ws:
        print("!! 无 CDP 目标（未见 gallery_v2 标签）")
        # 打印所有标签帮助定位
        try:
            allt = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
            print("   现有标签:")
            for t in allt:
                print(f"     - {t.get('type')}: {t.get('url','')[:110]}")
        except Exception as e:
            print(f"   列标签失败: {e}")
        return 2

    _id = [0]

    def rpc(method, params=None, tmo=60):
        _id[0] += 1
        d = {"id": _id[0], "method": method}
        if params:
            d["params"] = params
        ws.send(json.dumps(d))
        end = time.time() + tmo
        while time.time() < end:
            try:
                msg = json.loads(ws.recv())
            except Exception:
                return None
            if msg.get("id") == _id[0]:
                return msg.get("result")
        return None

    rpc("Runtime.enable")
    rpc("Log.enable")
    rpc("Page.enable")

    # 收集控制台错误
    errors = []
    for _ in range(30):
        r = rpc("Runtime.evaluate",
                {"expression": "document.readyState", "returnByValue": True})
        rs = (r or {}).get("result", {}).get("value")
        if rs == "complete":
            break
        time.sleep(0.3)

    print("=" * 80)
    print("页面基础状态")
    print("=" * 80)
    for expr, label in (
        ("location.href", "URL"),
        ("document.title", "title"),
        ("document.readyState", "readyState"),
        ("document.body ? document.body.innerHTML.length : -1", "bodyLen"),
        ("document.querySelectorAll('script').length", "scriptCount"),
        ("JSON.stringify(Array.from(document.querySelectorAll('script')).map(s=>s.src||'(inline)'))", "scripts"),
        ("typeof l2State", "typeof l2State"),
        ("typeof COSTUME", "typeof COSTUME"),
        ("document.querySelectorAll('canvas').length", "canvasCount"),
    ):
        r = rpc("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        val = (r or {}).get("result", {}).get("value")
        print(f"  {label:<16} {json.dumps(val, ensure_ascii=False)[:260]}")

    # 抓最近的控制台消息
    print("\n" + "=" * 80)
    print("控制台异常（若有）")
    print("=" * 80)
    for _ in range(20):
        try:
            msg = json.loads(ws.recv())
        except Exception:
            break
        m = msg.get("method")
        if m in ("Log.entryAdded", "Runtime.exceptionThrown"):
            params = msg.get("params", {})
            entry = params.get("entry") or params.get("exceptionDetails") or {}
            txt = entry.get("text") or entry.get("exception", {}).get("description") or ""
            if txt:
                errors.append(txt[:200])
    if errors:
        for e in errors[:10]:
            print(f"  !! {e}")
    else:
        print("  （未捕获到异常消息）")

    # 直接看能否 fetch 关键资源
    print("\n" + "=" * 80)
    print("关键资源可达性（页内 fetch）")
    print("=" * 80)
    r = rpc("Runtime.evaluate", {
        "expression": """(async()=>{
          const urls=['./costume_params.json','./motion_curve_sets.json',
                      './l2d_runtime_meta.json','./param_drawables.json',
                      './touchareas.json','./vendor/live2d/live2dcubismcore.min.js'];
          const out={};
          for(const u of urls){
            try{ const r=await fetch(u,{cache:'no-store'});
              out[u]=r.ok?('OK '+r.status):('FAIL '+r.status);
            }catch(e){ out[u]='ERR '+String(e).slice(0,40); }
          }
          return out;
        })()""", "awaitPromise": True, "returnByValue": True})
    print(f"  {json.dumps((r or {}).get('result',{}).get('value'), ensure_ascii=False, indent=1)}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())