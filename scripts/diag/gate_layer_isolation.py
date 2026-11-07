# -*- coding: utf-8 -*-
"""gate_layer_isolation.py — 逐层隔离，找出真正的不确定源（只读，CDP）。

## 为什么必须停下来做这个

之前 4 轮我都在「猜某一层然后关掉」，结果：
```
关呼吸     → 差异 4
关物理     → 差异 129（更糟！）
```
**盲试无效**。必须**逐层单独关闭**，量化每层的影响，一次定死。

## 设计

同一动作组（yilishabai_6/effect，差异最大）跑 6 个配置，每个配置两个独立会话：
```
C0  什么都不关（对照组）
C1  只停 ticker
C2  停 ticker + 关呼吸
C3  停 ticker + 关眨眼
C4  停 ticker + 关视线
C5  停 ticker + 关物理
```
输出：每个配置的 L1（drawOps + partOps）跨会话差异数。
⇒ 差异最小的配置就是正确的冻结方案。

⚠️ **不假设方法名正确**：每个层关闭前先探测它真实的方法名与字段，
   打印「关闭前/后该方法是否真的被替换」以免假关。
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
  const npart=(typeof c.getPartCount==='function')?c.getPartCount():0;
  const po=[]; for(let i=0;i<npart;i++){
    try{ po.push(+Number(c.getPartOpacityByIndex(i)).toFixed(3)); }catch(e){ po.push(null); } }
  let ct=null;
  try{
    const qm=im.motionManager.queueManager||null;
    const arr=(qm&&(qm._motions||qm.motions))||[];
    const e=arr[0]||null;
    if(e){ const st=e._startTimeSeconds, c2=e._stateTimeSeconds;
      if(typeof st==='number'&&typeof c2==='number') ct=+Math.max(0,c2-st).toFixed(3); }
  }catch(x){}
  return {o:o, po:po, ct:ct};
})()"""

# 每层的"真实方法名"探测 + 关闭
LAYER_PROBE = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const out={};
  const desc=(obj,label)=>{
    if(!obj) return label+': 对象不存在';
    const own=Object.keys(obj).slice(0,15);
    const proto=Object.getOwnPropertyNames(Object.getPrototypeOf(obj)||{})
      .filter(k=>/update|evaluate|set|apply/i.test(k)).slice(0,10);
    return label+': own='+JSON.stringify(own)+' proto='+JSON.stringify(proto);
  };
  out.breath=desc(im.breath,'breath');
  out.eyeBlink=desc(im.eyeBlink,'eyeBlink');
  out.focus=desc(im.focusController,'focus');
  out.physics=desc(im.physics,'physics');
  out.hasBreath=!!im.breath; out.hasBlink=!!im.eyeBlink;
  out.hasFocus=!!im.focusController; out.hasPhysics=!!im.physics;
  return out;
})()"""

CLOSE = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const which=%s;
  const res={};
  const tryOff=(obj,names,label)=>{
    if(!obj){ res[label]='无对象'; return false; }
    let done=false;
    for(const n of names){
      try{
        if(typeof obj[n]==='function' && !obj['__off_'+n]){
          obj['__off_'+n]=obj[n];
          obj[n]=function(){ };
          done=true;
          res[label]='已关 '+n;
          break;
        }
      }catch(e){}
    }
    if(!done) res[label]='未找到可关方法 names='+JSON.stringify(names);
    return done;
  };
  if(which==='ticker'){ try{ a.ticker.stop(); res.ticker='stopped'; }catch(e){ res.ticker='err'; } }
  if(which==='breath') tryOff(im.breath,['updateParameters','update','apply'],'breath');
  if(which==='blink')  tryOff(im.eyeBlink,['updateParameters','update','apply'],'blink');
  if(which==='focus')  tryOff(im.focusController,['update','updateFocus'],'focus');
  if(which==='physics') tryOff(im.physics,['evaluate','update','apply'],'physics');
  return res;
})()"""


def sess(port, profile, layers):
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

    probe = ev(LAYER_PROBE)
    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    time.sleep(0.5)

    closed = []
    for L in layers:
        r = ev(CLOSE % json.dumps(L))
        closed.append((L, r))
    time.sleep(0.1)

    # 精确设帧
    ev("""(()=>{
      const a=l2State&&l2State.app;
      const im=a.stage.children[0].internalModel;
      const qm=im.motionManager.queueManager||null;
      const arr=(qm&&(qm._motions||qm.motions))||[];
      const e=arr[0]||null;
      if(!e) return {err:'no entry'};
      const st=e._startTimeSeconds;
      if(typeof st!=='number') return {err:'no start'};
      try{ e._stateTimeSeconds = st + 1.75; }catch(x){}
      return {ok:true};
    })()""")
    time.sleep(0.1)
    ev("""(()=>{ const a=l2State&&l2State.app;
      try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
      try{ a.renderer.render(a.stage); }catch(e){} return true; })()""")
    time.sleep(0.12)
    sn = ev(SNAP)
    ws.close()
    return sn, {"probe": probe, "closed": closed}


def diff_l1(a, b):
    do = sum(1 for i in range(min(len(a["o"]), len(b["o"])))
             if a["o"][i] is not None and b["o"][i] is not None
             and abs(a["o"][i] - b["o"][i]) > 1e-3)
    dpo = sum(1 for i in range(min(len(a["po"]), len(b["po"])))
              if a["po"][i] is not None and b["po"][i] is not None
              and abs(a["po"][i] - b["po"][i]) > 1e-3)
    return do, dpo


CONFIGS = [
    ("C0 什么都不关", []),
    ("C1 停ticker", ["ticker"]),
    ("C2 +呼吸", ["ticker", "breath"]),
    ("C3 +眨眼", ["ticker", "blink"]),
    ("C4 +视线", ["ticker", "focus"]),
    ("C5 +物理", ["ticker", "physics"]),
]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_layer_isolation'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print("=" * 96)
    print(f"逐层隔离：{MODEL} / {GROUP}（每配置 2 个独立会话）")
    print("=" * 96)
    base = os.path.join(P.ROOT, ".diag", "layeriso")
    os.makedirs(base, exist_ok=True)

    first_probe = None
    rows = []
    port = 12900
    for label, layers in CONFIGS:
        port_a, port_b = port, port + 2
        port += 4
        sa, ma = sess(port_a, os.path.join(base, f"{label}_a"), layers)
        sb, mb = sess(port_b, os.path.join(base, f"{label}_b"), layers)
        if first_probe is None and ma:
            first_probe = ma
        if not sa or not sb:
            rows.append((label, "数据缺失", None, None, ""))
            continue
        do, dpo = diff_l1(sa, sb)
        ct = (sa.get("ct"), sb.get("ct"))
        detail = ""
        if ma and ma.get("closed"):
            detail = "; ".join(f"{L}:{json.dumps(r, ensure_ascii=False)[:40]}"
                               for L, r in ma["closed"])
        rows.append((label, f"drawOps {do} / Part {dpo}", do, dpo, f"ct={ct} {detail}"))

    print(f"\n  {'配置':<16}{'跨会话差异':<22}{'判决':<10}")
    print("  " + "-" * 92)
    for label, res, do, dpo, detail in rows:
        if do is None:
            verdict = "?"
        elif do == 0 and dpo == 0:
            verdict = "✅ 0"
        elif do <= 3:
            verdict = "⚠️ 微量"
        else:
            verdict = "🔴 大"
        print(f"  {label:<16}{res:<22}{verdict:<10}")
        if detail:
            print(f"      {detail[:150]}")

    if first_probe:
        print("\n  " + "=" * 92)
        print("  层对象真实结构（用于确认'关闭'是否真的命中方法名）：")
        for k in ("breath", "eyeBlink", "focus", "physics"):
            print(f"    {first_probe.get(k)}")

    print("\n" + "=" * 92)
    print("结论")
    print("=" * 92)
    best = [r for r in rows if r[2] is not None and r[2] == 0 and r[3] == 0]
    if best:
        print(f"  ✅ 以下配置实现跨会话 0 差异：")
        for label, res, _d, _p, _det in best:
            print(f"     {label}  ({res})")
    else:
        print("  🔴 没有任何配置达到 0 差异 ⇒ 还有未识别的非确定性源")
        mn = min((r[2] for r in rows if r[2] is not None), default=None)
        if mn is not None:
            print(f"     最小差异 = {mn} 个 drawable")
            for label, res, do, _p, _d in rows:
                if do == mn:
                    print(f"     最好的是: {label} ({res})")
    return 0


if __name__ == "__main__":
    sys.exit(main())