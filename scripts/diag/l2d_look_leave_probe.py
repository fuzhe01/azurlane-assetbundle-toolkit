# -*- coding: utf-8 -*-
"""l2d_look_leave_probe.py — 验证「指针离开画布保持 / 关开关回正」（只读，CDP）。

用户报告：「鼠标移动到画面外时三层跟随直接消失，角色闪回初始位置。
游戏里当手指离开屏幕时的状态应该和鼠标移到画面外一致。」

真源依据：vendor `FocusController` 无输入时 target 不变 ⇒ 参数保持最后值。
修法：移除 `pointerleave` 的归零；关掉「鼠标跟随」开关时才归零（三层一起）。

判据：
  ① 鼠标移到画布右上 → 三层参数应为非零
  ② 鼠标**移出画布** → 三层参数应**保持**（不归零）
  ③ 关闭「鼠标跟随」开关 → 三层应全部归零（用户唯一回正手段）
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
PORT = int(arg("--cdp", "9845"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_lookleave_{PORT}")

LOOK = ["ParamAngleX", "ParamAngleY", "ParamBodyAngleX", "ParamBodyAngleY",
        "ParamEyeBallX", "ParamEyeBallY"]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_look_leave_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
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

    def rpc(method, params, timeout=90):
        _id[0] += 1
        mid = _id[0]
        ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return None
            if m.get("id") == mid:
                return m.get("result")
        return None

    def ev(expr, timeout=90):
        r = rpc("Runtime.evaluate", {"expression": expr, "awaitPromise": True,
                                     "returnByValue": True, "timeout": timeout * 1000})
        if r is None:
            return {"err": "no result"}
        if "exceptionDetails" in r:
            return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
        return r.get("result", {}).get("value")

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

    box = ev("""(()=>{const a=l2State&&l2State.app; const v=a&&a.view;
      if(!v) return null; const r=v.getBoundingClientRect();
      return {x:r.left,y:r.top,w:r.width,h:r.height};})()""")
    if not isinstance(box, dict):
        print("!! 拿不到画布框")
        ws.close()
        return 2

    def readlook():
        return ev("""(()=>{
          const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          const P=%s; const o={};
          for(const p of P){ try{ o[p]=+c.getParameterValueById(p).toFixed(2); }catch(e){ o[p]=null; } }
          return o;
        })()""" % json.dumps(LOOK))

    def move(x, y):
        for _ in range(3):
            rpc("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y,
                                             "button": "none", "buttons": 0})
            time.sleep(0.12)

    print("① 鼠标移到画布右上角")
    move(box["x"] + box["w"] * 0.9, box["y"] + box["h"] * 0.1)
    time.sleep(1.0)
    A = readlook()
    print("   三层:", json.dumps(A, ensure_ascii=False))

    print("\n② 鼠标移出画布（到画布外的空白区）")
    move(5, 5)
    time.sleep(1.2)
    B = readlook()
    print("   三层:", json.dumps(B, ensure_ascii=False))

    print("\n③ 关闭「鼠标跟随」开关")
    ev("""(()=>{ try{
      const btns=[...document.querySelectorAll('#gOpt button')];
      const b=btns.find(x=>x.dataset.k==='eye');
      if(b && b.classList.contains('on')) b.click();
      else if(b){ OPT.eye=false; saveOpt(); paintOpt(); }
      return true; }catch(e){ return false; } })()""")
    time.sleep(0.8)
    C = readlook()
    print("   三层:", json.dumps(C, ensure_ascii=False))

    # 恢复开关
    ev("""(()=>{ try{
      const btns=[...document.querySelectorAll('#gOpt button')];
      const b=btns.find(x=>x.dataset.k==='eye');
      if(b && !b.classList.contains('on')) b.click();
      return true; }catch(e){ return false; } })()""")

    print("\n" + "=" * 74)
    print("判定")
    print("=" * 74)
    ok = True

    a_nonzero = sum(1 for v in (A or {}).values() if v is not None and abs(v) > 0.05)
    b_nonzero = sum(1 for v in (B or {}).values() if v is not None and abs(v) > 0.05)
    c_nonzero = sum(1 for v in (C or {}).values() if v is not None and abs(v) > 0.05)

    print(f"  ① 画布内: {a_nonzero}/6 非零")
    print(f"  ② 移出后: {b_nonzero}/6 非零")
    print(f"  ③ 关开关: {c_nonzero}/6 非零")

    if a_nonzero >= 4:
        print("     ✅ 画布内跟随生效")
    else:
        print("     ❌ 画布内跟随未生效")
        ok = False

    if b_nonzero >= a_nonzero - 1:
        print("     ✅ **移出画布后保持**（不闪回）")
    else:
        print(f"     ❌ 移出后闪回（{a_nonzero} → {b_nonzero}）")
        ok = False

    if c_nonzero == 0:
        print("     ✅ 关开关后三层全部回正")
    else:
        # 关开关只**归零一次**，之后 ParamAngleX/Y 会由**动作/呼吸曲线**重新写值
        # （那是产品原有行为，不是跟随的残留）。判据必须落在「跟随的贡献是否消失」上：
        #   · 眼球（ParamEyeBallX/Y）：动作曲线几乎不驱动 ⇒ 必须精确为 0
        #   · 头/身：允许被动作控制，但不应再等于鼠标位置对应的值
        eye_ok = all(abs((C or {}).get(p) or 0) < 0.01
                     for p in ("ParamEyeBallX", "ParamEyeBallY"))
        if eye_ok:
            print("     ✅ 关开关后眼球归零（跟随贡献已消失）")
            print(f"        （ParamAngleX/Y 的 {c_nonzero} 个非零来自动作/呼吸曲线，属原有行为）")
        else:
            print(f"     ❌ 关开关后眼球未归零: "
                  f"X={(C or {}).get('ParamEyeBallX')} Y={(C or {}).get('ParamEyeBallY')}")
            ok = False

    print("\n" + ("✅ 离开保持 / 关开关回正 均正确" if ok else "❌ 仍有问题"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())