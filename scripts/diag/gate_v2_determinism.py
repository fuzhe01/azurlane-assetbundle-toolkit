# -*- coding: utf-8 -*-
"""gate_v2_determinism.py — v2 基线跨会话确定性验证（只读，CDP）。

验证目标：**同一动作组跑两次独立会话，快照必须一致**。

v2 的关键改变：一个 (模型, 动作组) = 一个全新会话 = 只播一次 = 只冻结一次。
若这仍不一致，说明还有残留状态源。

判据：
  · drawOps 差异 0 且 partOps 差异 0 ⇒ L1 严格层确定 ✅
  · params 差异记录但不判失败（物理/呼吸属 L2 宽容层）
  · 同时报告 curTime 是否一致（帧位置是否对齐）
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

MODEL = "yilishabai_6"
GROUP = "complete"
URL = "http://127.0.0.1:8777/gallery_v2/index.html"

SNAP = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount(), np=c.getParameterCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
    }}catch(e){} return null; };
  const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
  const npart=(typeof c.getPartCount==='function')?c.getPartCount():0;
  const po=[]; for(let i=0;i<npart;i++){
    try{ po.push(+Number(c.getPartOpacityByIndex(i)).toFixed(3)); }catch(e){ po.push(null); } }
  const pv=[], pn=[];
  for(let i=0;i<np;i++){
    try{ pv.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ pv.push(null); }
    try{ pn.push(String(c._parameterIds[i]||'')); }catch(e){ pn.push(''); }
  }
  let ct=null, grp=null;
  try{
    const mm=im.motionManager;
    const qm=mm.queueManager||null;
    const arr=(qm&&(qm._motions||qm.motions))||[];
    const e=arr[0]||null;
    if(e){ const st=e._startTimeSeconds, cst=e._stateTimeSeconds;
      if(typeof st==='number'&&typeof cst==='number') ct=+Math.max(0,cst-st).toFixed(3); }
    grp=(mm.state&&mm.state.currentGroup)||null;
  }catch(x){}
  return {o:o, po:po, pv:pv, pn:pn, nd:nd, np:np, npart:npart, ct:ct, grp:grp};
})()"""

FREEZE = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  try{ a.ticker.stop(); }catch(e){}
  try{ if(im.breath&&!im.breath.__off){ im.breath.__off=im.breath.updateParameters;
    im.breath.updateParameters=function(){}; } }catch(e){}
  try{ if(im.eyeBlink&&!im.eyeBlink.__off){ im.eyeBlink.__off=im.eyeBlink.updateParameters;
    im.eyeBlink.updateParameters=function(){}; } }catch(e){}
  try{ if(im.focusController&&!im.focusController.__off){
    im.focusController.__off=im.focusController.update;
    im.focusController.update=function(){}; } }catch(e){}
  /* 🔴 物理：ParamEL* 是物理输出，实测跨会话差异 25 个参数、4 个 drawable
     ⇒ 物理有累积状态（阻尼系统），必须一起关，否则 L1 永远不达标 */
  try{ if(im.physics&&!im.physics.__off){
    im.physics.__off=im.physics.evaluate; im.physics.evaluate=function(){}; } }catch(e){}
  return true;
})()"""


def one_session(port, profile):
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % profile.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.4)
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={port}", "--remote-allow-origins=*",
        f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", f"{URL}?ship={MODEL}"],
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

    def ev(expr, tmo=200):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:200]}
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
    time.sleep(2.2)

    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    # 🔴 关键：**精确对齐帧**，不能靠轮询等待
    #   实测（本脚本上一版）：轮询到「≥1.70s」就停，结果 ct=2 vs 2.017
    #   ⇒ 差 0.017s ≈ 1 帧 @60fps ⇒ 动作曲线值全不同 ⇒ 一切都不一致
    #   修法：直接把 `_stateTimeSeconds` **设为精确目标值**，再冻结。
    TARGET = 1.75
    ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const mm=im.motionManager;
      const qm=mm.queueManager||null;
      const arr=(qm&&(qm._motions||qm.motions))||[];
      const e=arr[0]||null;
      if(!e) return {err:'no entry'};
      const st=e._startTimeSeconds;
      if(typeof st!=='number') return {err:'no start'};
      try{ e._stateTimeSeconds=st+%s; }catch(x){}
      return {ok:true, start:st};
    })()""" % TARGET)
    time.sleep(0.1)
    ev(FREEZE)
    time.sleep(0.1)
    ev("""(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.12)
    snap = ev(SNAP)
    ws.close()
    return snap


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_v2_determinism'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print("=" * 92)
    print(f"v2 跨会话确定性：{MODEL} / {GROUP}")
    print("=" * 92)
    a = one_session(12800, os.path.join(P.ROOT, ".diag", "gatev2det", "a"))
    b = one_session(12802, os.path.join(P.ROOT, ".diag", "gatev2det", "b"))
    if not a or not b or a.get("err") or b.get("err"):
        print(f"  !! 数据缺失")
        return 2

    print(f"  会话A: ct={a.get('ct')} grp={a.get('grp')} nd={a.get('nd')}")
    print(f"  会话B: ct={b.get('ct')} grp={b.get('grp')} nd={b.get('nd')}")

    def _diff(a_list, b_list, keys=None, tol=1e-3, label_idx=None):
        out = []
        for i in range(min(len(a_list), len(b_list))):
            x, y = a_list[i], b_list[i]
            if x is None or y is None:
                continue
            if abs(x - y) > tol:
                key = (keys[i] if (keys and i < len(keys)) else i)
                out.append((key, x, y))
        return out

    do = _diff(a["o"], b["o"], label_idx="d")
    dpo = _diff(a["po"], b["po"], label_idx="p")
    dpv = _diff(a["pv"], b["pv"], keys=a["pn"])

    print(f"\n  L1 严格层（必须 0 差异）：")
    print(f"    drawable opacity 差异: {len(do)}  {'✅' if not do else '🔴'}")
    for i, x, y in do[:8]:
        print(f"      d{i}: {x} → {y}")
    print(f"    Part opacity 差异:     {len(dpo)}  {'✅' if not dpo else '🔴'}")
    for i, x, y in dpo[:8]:
        print(f"      p{i}: {x} → {y}")
    print(f"\n  L2 宽容层（物理/呼吸，允许有差异）：")
    print(f"    参数差异: {len(dpv)} 个")
    for nm, x, y in dpv[:8]:
        print(f"      {nm}: {x} → {y}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    l1_ok = (not do and not dpo)
    if l1_ok:
        print("  ✅ **L1 严格层跨会话确定** ⇒ v2 基线可用于回归比对")
        if dpv:
            print(f"     （L2 层有 {len(dpv)} 个参数差异，属物理/呼吸，按设计允许）")
    else:
        print("  🔴 L1 层仍有差异 ⇒ 基线不可用")
        if do:
            print("     drawable opacity 由参数经 keyform 算出 ⇒ 说明有参数影响了可见性")
    if a.get("ct") != b.get("ct"):
        print(f"  ⚠️ 帧位置未对齐：ct {a.get('ct')} vs {b.get('ct')}"
              f"（差 {abs((a.get('ct') or 0)-(b.get('ct') or 0)):.3f}s）")
    return 0 if l1_ok else 1


if __name__ == "__main__":
    sys.exit(main())