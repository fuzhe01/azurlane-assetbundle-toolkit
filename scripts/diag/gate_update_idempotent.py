# -*- coding: utf-8 -*-
"""gate_update_idempotent.py — drawable opacity 是否是 `update()` 的确定函数（只读，CDP）。

## 逻辑

前面已经测出：
```
curTime 完全相同（0.817 vs 0.817）
但 drawable opacity 差异 65 个
Part opacity 差异 0 个
```

⇒ 排除「帧不对齐」「物理」「呼吸」。

那就只剩一种可能：**`core.update()` 本身不幂等** ——
同样的参数输入，多次调用得到不同的 drawable opacity。

## 测法（纯确定性检验，不跨会话）

在同一冻结态下：
  ① 读 drawOps（第 1 次）
  ② `core.update()`
  ③ 读 drawOps（第 2 次）
  ④ 再 `core.update()`
  ⑤ 读 drawOps（第 3 次）
  ⑥ 比较三次

若三次不同 ⇒ **update 不幂等** ⇒ drawable opacity 不能作 L1 判据
若三次相同 ⇒ update 幂等 ⇒ 问题在「参数输入不同」（尽管 curTime 同）

同时对参数也做同样检验，用于区分「输入变了」还是「计算不稳定」。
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
PORT = 13100
PROFILE = os.path.join(P.ROOT, ".diag", "gateidem", "s")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"

READ = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const nd=c.getDrawableCount(), np=c.getParameterCount();
  const OP=(i)=>{ try{
    for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
      if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(4);
    }}catch(e){} return null; };
  const o=[]; for(let i=0;i<nd;i++) o.push(OP(i));
  const pv=[]; for(let i=0;i<np;i++){
    try{ pv.push(+c.getParameterValueByIndex(i).toFixed(4)); }catch(e){ pv.push(null); } }
  const npart=(typeof c.getPartCount==='function')?c.getPartCount():0;
  const po=[]; for(let i=0;i<npart;i++){
    try{ po.push(+Number(c.getPartOpacityByIndex(i)).toFixed(4)); }catch(e){ po.push(null); } }
  return {o:o, pv:pv, po:po};
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('gate_update_idempotent'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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
    for _ in range(120):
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
        print("!! 未就绪")
        ws.close()
        return 2
    time.sleep(2.2)

    # 播 + 精确设帧 + 冻结
    ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
       % json.dumps(GROUP))
    time.sleep(0.5)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.12)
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
      return {ok:true, ct:1.75};
    })()""")
    time.sleep(0.12)

    print("=" * 88)
    print(f"测试 update() 幂等性：{MODEL} / {GROUP}（同冻结态，连续 4 次）")
    print("=" * 88)

    runs = []
    for i in range(4):
        if i > 0:
            ev("""(()=>{ const a=l2State&&l2State.app;
              try{ a.stage.children[0].internalModel.coreModel.update(); }catch(e){}
              return true; })()""")
            time.sleep(0.08)
        r = ev(READ)
        if not isinstance(r, dict) or r.get("err"):
            print(f"  第{i+1}次读取失败: {r}")
            continue
        runs.append(r)
        print(f"  第{i+1}次: drawOps 非零={sum(1 for x in r['o'] if x and x>0.01)}  "
              f"params 非零={sum(1 for x in r['pv'] if x and abs(x)>1e-6)}  "
              f"Part 非零={sum(1 for x in r['po'] if x and x>0.01)}")

    print("\n" + "=" * 88)
    print("比对（同冻结态，只差一次 update()）")
    print("=" * 88)
    if len(runs) < 2:
        print("  有效读数不足")
        ws.close()
        return 2

    def cmp(i):
        b = runs[0]
        r = runs[i]
        do = sum(1 for k in range(min(len(b["o"]), len(r["o"])))
                 if b["o"][k] is not None and r["o"][k] is not None
                 and abs(b["o"][k] - r["o"][k]) > 1e-3)
        dpv = sum(1 for k in range(min(len(b["pv"]), len(r["pv"])))
                  if b["pv"][k] is not None and r["pv"][k] is not None
                  and abs(b["pv"][k] - r["pv"][k]) > 1e-6)
        dpo = sum(1 for k in range(min(len(b["po"]), len(r["po"])))
                  if b["po"][k] is not None and r["po"][k] is not None
                  and abs(b["po"][k] - r["po"][k]) > 1e-3)
        return do, dpv, dpo

    all_idem = True
    for i in range(1, len(runs)):
        do, dpv, dpo = cmp(i)
        ok = (do == 0 and dpv == 0 and dpo == 0)
        if not ok:
            all_idem = False
        print(f"  第1次 vs 第{i+1}次: drawOps {do} / params {dpv} / Part {dpo}  "
              f"{'✅ 幂等' if ok else '🔴 不幂等'}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if all_idem:
        print("  ✅ **`core.update()` 是幂等的**（同参数多次调用结果相同）")
        print("     ⇒ drawable opacity 可以作 L1 判据")
        print("     ⇒ 跨会话差异必然来自**参数输入不同**，需继续查参数来源")
    else:
        print("  🔴 **`core.update()` 不幂等** ⇒ drawable opacity 不能作严格判据")
        print("     这意味着：即使参数完全相同，画面也可能不同")
        print("     ⇒ 基线只能用**参数**和**像素差异率上限**，不能用逐 drawable 精确比对")
    ws.close()
    return 0 if all_idem else 1


if __name__ == "__main__":
    sys.exit(main())