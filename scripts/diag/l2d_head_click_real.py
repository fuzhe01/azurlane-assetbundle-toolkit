# -*- coding: utf-8 -*-
"""l2d_head_click_real.py — 用**完整真实路径**验证 head 派发（只读，CDP）。

前两次探针都失败，根因是**坐标系搞错**（记下来）：
  · `hitAt(x,y)` / `__L2_HIT(x,y)` 收的是 **V 空间坐标**（模型本地）
  · `localHit(cx,cy)` / `localHitAll(cx,cy)` 收的是 **clientX/clientY 屏幕坐标**
  · 产品真实点击走 `wrap.onDown(e)` → `localHitAll(e.clientX,e.clientY)` → V 空间
  ⇒ 把 `__L2_SCREENOF` 的返回值（屏幕坐标）直接喂给 `__L2_HIT` 必得 null（假红）。

本版只走真实路径：
  ① `__L2_SCREENOF(area)` 拿屏幕点
  ② 在 `wrap` 上派发 pointerdown/pointerup（补齐 button/pointerId/pointerType）
  ③ 读 `motionManager.state.currentGroup`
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11600
PROFILE = os.path.join(ROOT, ".diag", f"chrome_headclick_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_head_click_real'):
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

    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)

    print("=" * 88)
    print("真实点击验证（坐标系正确：只走 clientX/clientY 路径）")
    print("=" * 88)

    for area in ("TouchHead", "TouchBody", "TouchSpecial"):
        r = ev("""(async()=>{
          const w=ms=>new Promise(r=>setTimeout(r,ms));
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          /* ⚠️ 必须用 `#l2wrap`：产品把 onDown/onMove/onUp 绑在这个 div 上
             （index.html:1747 `const wrap=document.getElementById('l2wrap')`）。
             用 canvas.parentElement 会**绑错元素** ⇒ 事件根本没进 onDown（本轮踩过）。 */
          const wrap=document.getElementById('l2wrap');
          if(!wrap) return {err:'无 #l2wrap'};
          const scr=window.__L2_SCREENOF?window.__L2_SCREENOF(%s):null;
          if(!scr) return {err:'__L2_SCREENOF 返回 null'};
          const before=(im.motionManager.state&&im.motionManager.state.currentGroup)||null;
          const x=scr.cx, y=scr.cy;
          const mk=(type,btn,bts)=>new PointerEvent(type,{clientX:x,clientY:y,bubbles:true,
            cancelable:true,pointerId:1,pointerType:'touch',isPrimary:true,button:btn,buttons:bts});
          wrap.dispatchEvent(mk('pointerdown',0,1));
          await w(160);
          wrap.dispatchEvent(mk('pointerup',0,0));
          await w(1500);
          const after=(im.motionManager.state&&im.motionManager.state.currentGroup)||null;
          return {before:before, after:after, x:x, y:y};
        })()""" % json.dumps(area))
        if isinstance(r, dict) and not r.get("err"):
            want = {"TouchHead": "touch_head", "TouchBody": "touch_body",
                    "TouchSpecial": "touch_special"}[area]
            got = str(r.get("after") or "")
            ok = got.lower() == want
            print(f"\n  {area:<15} 屏幕点=({r.get('x')}, {r.get('y')})")
            print(f"    {r.get('before')} → **{got}**   "
                  f"{'✅ 正确' if ok else f'🔴 期望 {want}'}")
        else:
            print(f"\n  {area:<15} !! {r}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())