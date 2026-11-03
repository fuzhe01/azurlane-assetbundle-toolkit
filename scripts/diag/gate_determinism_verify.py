# -*- coding: utf-8 -*-
"""gate_determinism_verify.py — 验证「关掉非确定性层」后基线可复现（跨会话）。

做法：
  ① 起会话 A：冻结 idle → 快照 → 存 A
  ② 关会话，起会话 B（全新进程）：同流程 → 存 B
  ③ 比对 A/B 的 drawOps / params，必须 0 差异
  ④ 再对 touch_drag1 重复一遍（动作态，含物理）

判据：
  · 若 0 差异 ⇒ 基线可复现 ✅
  · 若仍有差异 ⇒ 列出具体参数名，判断是哪个层泄漏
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

MODEL = "ougen_8"
PORT_BASE = 12400
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"

SNAP = """(()=>{
  const a=l2State&&l2State.app;
  const c=a.stage.children[0].internalModel.coreModel;
  const nd=c.getDrawableCount(), np=c.getParameterCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
    }}catch(e){} return null; };
  const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
  const p=[], n=[];
  for(let i=0;i<np;i++){
    try{ p.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ p.push(null); }
    try{ n.push(String(c._parameterIds[i]||'')); }catch(e){ n.push(''); }
  }
  return {o:o, p:p, n:n, nd:nd, np:np};
})()"""


def run_session(port, group):
    profile = os.path.join(P.ROOT, ".diag", f"chrome_detv_{port}")
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % profile)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={port}", "--remote-allow-origins=*",
        f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
        try:
            for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")):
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
        return None

    st = [0]

    def ev(expr, tmo=300):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(120):
        if ev(ready) is True:
            break
        time.sleep(0.5)
    else:
        ws.close()
        return None
    time.sleep(2.5)

    # 冻结协议（与 gate_baseline 一致）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(1.8)
    if group != "idle":
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(group))
        time.sleep(1.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.15)
    ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      try{ if(im.breath&&!im.breath.__off){ im.breath.__off=im.breath.updateParameters;
        im.breath.updateParameters=function(){}; } }catch(e){}
      try{ if(im.eyeBlink&&!im.eyeBlink.__off){ im.eyeBlink.__off=im.eyeBlink.updateParameters;
        im.eyeBlink.updateParameters=function(){}; } }catch(e){}
      try{ if(im.focusController&&!im.focusController.__off){
        im.focusController.__off=im.focusController.update;
        im.focusController.update=function(){}; } }catch(e){}
      return true;
    })()""")
    time.sleep(0.12)
    ev("""(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.15)

    sn = ev(SNAP)
    ws.close()
    return sn


def compare(a, b, label):
    if not a or not b or a.get("err") or b.get("err"):
        print(f"  {label}: 数据缺失 {a if not a else ''} {b if not b else ''}")
        return False
    do = []
    for i in range(min(len(a["o"]), len(b["o"]))):
        if a["o"][i] is None or b["o"][i] is None:
            continue
        if abs(a["o"][i] - b["o"][i]) > 1e-6:
            do.append((i, a["o"][i], b["o"][i]))
    dp = []
    for i in range(min(len(a["p"]), len(b["p"]))):
        if a["p"][i] is None or b["p"][i] is None:
            continue
        if abs(a["p"][i] - b["p"][i]) > 1e-6:
            nm = a["n"][i] if i < len(a["n"]) else str(i)
            dp.append((nm, a["p"][i], b["p"][i]))
    ok = (not do and not dp)
    print(f"  {label:<16} drawOps 差异 {len(do):>3}  params 差异 {len(dp):>3}  "
          f"{'✅ 一致' if ok else '🔴 不一致'}")
    for nm, x, y in dp[:8]:
        print(f"      {nm:<18} {x} → {y}")
    for i, x, y in do[:5]:
        print(f"      d{i} {x} → {y}")
    return ok


def main():
    all_ok = True
    for group in ("idle", "touch_drag1"):
        print(f"\n{'='*84}\n动作组: {group}（跨会话确定性）\n{'='*84}")
        a = run_session(PORT_BASE, group)
        b = run_session(PORT_BASE + 2, group)
        ok = compare(a, b, "会话A vs 会话B")
        if not ok:
            all_ok = False

    print("\n" + "=" * 84)
    print("判定")
    print("=" * 84)
    if all_ok:
        print("  ✅ **基线可复现**：关掉呼吸/眨眼/视线后，跨会话快照完全一致")
        print("     ⇒ 基线可用于回归比对")
    else:
        print("  🔴 仍有差异 ⇒ 还有非确定性层未关闭")
        print("     下一步：查差异参数属于哪个层（物理？partOpacity？）")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())