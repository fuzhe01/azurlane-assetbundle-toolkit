# -*- coding: utf-8 -*-
"""gate_positive_control.py — 阳性对照：故意制造回归，闸门必须红。

## 为什么必须做

今天最大的教训：闸门讨论「能不能抓住回归」时不能靠信心，要靠**故意改坏**。
历史上出现过「探针全绿但用户实测不对」（判定区 44→10 就是这种）。

## 三个必须被抓住的回归（都是今天真实发生过的）

| 编号 | 人为制造的缺陷 | 对应今天真实事故 |
|---|---|---|
| P1 | 让某个 drawable 的 opacity 强制为 0 | 判定区被禁用 / 件消失 |
| P2 | 让某个 Part 的 opacity 强制为 0 | 部件整体消失 |
| P3 | 改 `geomOf` 让它返回 null（禁用判定区） | **判定区 44→10** |

做法：
  ① 跑基线快照 A（正常）
  ② 注入缺陷 → 跑快照 B
  ③ 用闸门比 A vs B ⇒ **必须 FAIL**
  ④ 恢复页面（重启会话，缺陷不落盘）

判据：三个缺陷都必须被抓住，缺一即闸门不合格。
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
GROUP = "effect"
URL = "http://127.0.0.1:8777/gallery_v2/index.html"
PORT = 13200
PROFILE = os.path.join(P.ROOT, ".diag", "gatepos", "s")

SNAP = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
    }}catch(e){} return null; };
  const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
  const np=c.getParameterCount();
  const pv=[], pn=[];
  for(let i=0;i<np;i++){
    try{ pv.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ pv.push(null); }
    try{ pn.push(String(c._parameterIds[i]||'')); }catch(e){ pn.push(''); }
  }
  const npart=(typeof c.getPartCount==='function')?c.getPartCount():0;
  const po=[];
  for(let i=0;i<npart;i++){
    try{ po.push(+Number(c.getPartOpacityByIndex(i)).toFixed(3)); }catch(e){ po.push(null); } }
  return {drawOps:o, params:pv, paramNames:pn, partOps:po};
})()"""

INJECT = {
    "P1_drawable_zero": """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      /* 把一个原本可见的 drawable 强制隐藏 */
      const orig=c.getDrawableOpacity.bind(c);
      let target=-1;
      for(let i=0;i<c.getDrawableCount();i++){
        try{ if(orig(i)>0.8){ target=i; break; } }catch(e){}
      }
      if(target<0) return {err:'no target'};
      const fns=['getDrawableOpacity','getDrawableOpacityByIndex'];
      for(const fn of fns){
        if(typeof c[fn]==='function'){
          const o=c[fn].bind(c);
          c[fn]=function(i){ return (i===target)?0:o(i); };
        }
      }
      return {ok:true, target:target};
    })()""",
    "P2_part_zero": """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const fn='getPartOpacityByIndex';
      if(typeof c[fn]!=='function') return {err:'no fn'};
      const orig=c[fn].bind(c);
      let target=-1;
      for(let i=0;i<c.getPartCount();i++){
        try{ if(orig(i)>0.8){ target=i; break; } }catch(e){}
      }
      if(target<0) return {err:'no target'};
      c[fn]=function(i){ return (i===target)?0:orig(i); };
      return {ok:true, target:target};
    })()""",
    "P3_hitarea_disable": """(()=>{
      /* 模拟"判定区被禁用"：让 __L2_HITUSE 返回空 + 让 geomOf 等价失效 */
      const before = window.__L2_HITUSE? window.__L2_HITUSE().length : -1;
      try{
        if(window.__L2_HITUSE) window.__L2_HITUSE=()=>[];
        if(window.__L2_HITSHOW) window.__L2_HITSHOW=()=>[];
      }catch(e){}
      const after = window.__L2_HITUSE? window.__L2_HITUSE().length : -1;
      return {before:before, after:after};
    })()""",
}


def session(port, profile, inject=None):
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
        return None, None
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
        return None, None
    time.sleep(2.2)

    injres = None
    if inject:
        injres = ev(INJECT[inject])

    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    time.sleep(0.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.1)
    ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const qm=im.motionManager.queueManager||null;
      const arr=(qm&&(qm._motions||qm.motions))||[];
      const e=arr[0]||null;
      if(!e) return {err:'no entry'};
      const s=e._startTimeSeconds;
      if(typeof s!=='number') return {err:'no start'};
      try{ e._stateTimeSeconds = s + 1.75; }catch(x){}
      return {ok:true};
    })()""")
    time.sleep(0.1)
    ev("""(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.12)
    sn = ev(SNAP)
    ws.close()
    return sn, injres


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_positive_control'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print("=" * 92)
    print("阳性对照：故意注入缺陷，闸门必须 FAIL")
    print("=" * 92)

    base = os.path.join(P.ROOT, ".diag", "gatepos")
    os.makedirs(base, exist_ok=True)

    # 基线
    a, _ = session(PORT, os.path.join(base, "base"), None)
    if not a:
        print("!! 基线采集失败")
        return 2
    basep = os.path.join(base, "base.json")
    with open(basep, "w", encoding="utf-8") as f:
        json.dump({MODEL: {GROUP: a}}, f, ensure_ascii=False)
    print(f"  基线: 可见件 {sum(1 for x in a['drawOps'] if x and x>0.5)} 个")

    results = []
    port = PORT + 3
    for name in INJECT:
        s, inj = session(port, os.path.join(base, name), name)
        port += 3
        if not s:
            results.append((name, "采集失败", False, ""))
            continue
        curp = os.path.join(base, f"{name}.json")
        with open(curp, "w", encoding="utf-8") as f:
            json.dump({MODEL: {GROUP: s}}, f, ensure_ascii=False)
        # 用闸门比
        r = subprocess.run([sys.executable,
                            os.path.join(P.ROOT, "scripts", "diag", "gate_l2d.py"),
                            "--base", basep, "--cur", curp],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        caught = any("🔴" in ln for ln in (r.stdout or "").splitlines())
        detail = ""
        for ln in (r.stdout or "").splitlines():
            if "🔴" in ln and "/" in ln:
                detail = ln.strip()[:110]
                break
        results.append((name, "抓住" if caught else "**漏过**", caught,
                        f"{detail} | 注入={json.dumps(inj, ensure_ascii=False)[:50]}"))

    print(f"\n  {'缺陷':<22}{'结果':<12}详情")
    print("  " + "-" * 86)
    for name, verdict, ok, det in results:
        print(f"  {name:<22}{verdict:<12}{det[:70]}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    n_caught = sum(1 for _n, _v, ok, _d in results if ok)
    if n_caught == len(results):
        print(f"  ✅ **{n_caught}/{len(results)} 全部抓住** ⇒ 闸门有真实抓捕能力")
        print("     ⇒ A4（闸门自检）通过")
        return 0
    print(f"  🔴 只抓住 {n_caught}/{len(results)} ⇒ 闸门能力不足，需增强判据")
    for name, verdict, ok, det in results:
        if not ok:
            print(f"     漏过: {name}")
    return 1


if __name__ == "__main__":
    sys.exit(main())