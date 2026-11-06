# -*- coding: utf-8 -*-
"""l2d_head_dispatch.py — 查 TouchHead 点击后到底派发到什么（只读，CDP）。

用户报告：点 `TouchHead` 却播 `touch_drag1`（错误，应播 `touch_head`）。

理论上的派发链（源码）：
  hitAt(mx,my) → 返回 hitArea 的 **Name** → ACTION_MAP[name.toLowerCase()] 查动作
  `Name` 应当是 drawable 名（`TouchHead`）⇒ 查 `ACTION_MAP['touchhead']`

要查清 4 个环节：
  ① `hitAreas` 里 TouchHead 的 name / idx
  ② `ACTION_MAP['ougen_8']['touchhead']` 存在吗？内容是？
  ③ 若不存在，会不会 fallback 到别的键（如 rotation / 命名规则）
  ④ 真实调用 `hitAt` 在 head 中心点，实际返回哪个区名 + 派发到哪个动作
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11400
PROFILE = os.path.join(ROOT, ".diag", f"chrome_headdsp_{PORT}")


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

    r = ev("""(()=>{
      const out={};
      /* ① hitAreas 里的 head 相关 */
      const info=window.__L2_HITINFO?window.__L2_HITINFO():null;
      out.hitInfo = info ? info.filter(x=>/head|body|special/i.test(String(x.name))) : 'unavail';

      /* ② ACTION_MAP['ougen_8'] 的相关键 */
      const map=(window.__ACTIONMAP__)||null;
      let am=null;
      try{ am=(typeof ACTION_MAP!=='undefined'&&ACTION_MAP)?ACTION_MAP['ougen_8']:null; }catch(e){}
      if(am){
        out.amKeys = Object.keys(am).filter(k=>/head|body|special|drag1$/i.test(k)).slice(0,20);
        out.amHead = am['touchhead']||null;
        out.amBody = am['touchbody']||null;
        out.amSpecial = am['touchspecial']||null;
        out.amDrag1 = am['touchdrag1']||null;
        out.amTotal = Object.keys(am).length;
      } else out.am='ACTION_MAP 不可见';

      /* ③ 产品自己的判定：head 中心点命中什么 */
      const hi=(info||[]).find(x=>String(x.name).toLowerCase()==='touchhead');
      if(hi&&hi.canvas){
        const cx=(hi.canvas.x0+hi.canvas.x1)/2, cy=(hi.canvas.y0+hi.canvas.y1)/2;
        /* 转成画布坐标（hitAt 用的是模型 V 坐标还是屏幕？产品 hitAt 接的是 V 空间） */
        out.headCanvas={cx:cx, cy:cy, x0:hi.canvas.x0, x1:hi.canvas.x1,
                         y0:hi.canvas.y0, y1:hi.canvas.y1};
        out.hitAll_at_center = window.__L2_HITALL? window.__L2_HITALL(cx,cy):null;
      } else out.headCanvas='无 head 或 geometry';

      return out;
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("① hitAreas 里的 head/body/special")
    print("=" * 90)
    print(f"  {json.dumps(r.get('hitInfo'), ensure_ascii=False)[:400]}")

    print("\n" + "=" * 90)
    print("② ACTION_MAP 内容")
    print("=" * 90)
    print(f"  总键数: {r.get('amTotal')}")
    print(f"  相关键: {r.get('amKeys')}")
    for k in ("amHead", "amBody", "amSpecial", "amDrag1"):
        print(f"  {k:<12} {json.dumps(r.get(k), ensure_ascii=False)[:200]}")

    print("\n" + "=" * 90)
    print("③ head 中心点命中结果")
    print("=" * 90)
    print(f"  画的框: {json.dumps(r.get('headCanvas'), ensure_ascii=False)[:200]}")
    print(f"  hitAll: {json.dumps(r.get('hitAll_at_center'), ensure_ascii=False)}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    am = r.get("amHead")
    if not r.get("amTotal"):
        print("  !! ACTION_MAP 读不到（可能不是全局）")
    elif am is None:
        print("  🔴 **ACTION_MAP 里没有 'touchhead' 键** ⇒ 点 head 查不到动作")
        print("     ⇒ 前端会走兜底/轮转 ⇒ 播成 touch_drag1")
        print("     ⇒ 这就是用户报的错误")
    else:
        act = (am or {}).get("action")
        print(f"  ✅ 'touchhead' → action={act}")
        if act != "touch_head":
            print(f"  🔴 **期望 touch_head，实际 {act}** ⇒ 数据映射错了")

    ha = r.get("hitAll_at_center")
    if ha:
        print(f"\n  head 中心点命中集合: {ha}")
        if isinstance(ha, list) and "touchhead" not in [str(x).lower().replace('_','') for x in ha]:
            print("  ⚠️ 集合里没有 touchhead ⇒ head 框可能被别的区完全覆盖")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())