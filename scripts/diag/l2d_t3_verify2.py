# -*- coding: utf-8 -*-
"""l2d_t3_verify2.py — T3 可靠验证：用**参数状态**而非截图（只读，CDP）。

上一版（l2d_t3_verify_visual.py）的问题：
  `idle3/4/7` 截图长度完全相同（都是 532360），`idle` vs `idle3` 差异 **0.0%**
  ⇒ **截图没有更新**（切动作后只等 3.5s，那些待机还没播完就冻结在旧状态）
  ⇒ 矩阵数据不可信

本版改用**最可靠判据**：直接读参数值。
  ① 播 idle9（P91=1 P97=1 P352=1 ...）→ 记录全部参数
  ② 播 idle2（缺 P91/P97 曲线）→ 记录全部参数
  ③ 逐个对比：idle2 的参数值里，有多少**与 idle9 相同**（= 保持下来的）
  ④ 关键：这些「被保持」的参数值，是否就是 idle9 的非零构图值

这个方法绕开了「截图时机」这个不可控因素，纯数据判据。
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
PORT = int(arg("--cdp", "9955"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3v2_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_t3_verify2'):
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

    def ev(expr, timeout=300):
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

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, c=im.coreModel;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];

      /* 播放并等到「当前组 == 目标组」+ 稳定，再冻结 */
      const playWait=async(name, hardMaxMs)=>{
        try{ window.__l2play&&window.__l2play(name); }catch(e){}
        const t0=Date.now();
        /* 先等当前组切过去 */
        let waited=0;
        while(Date.now()-t0 < hardMaxMs){
          await w(300); waited+=300;
          const cg=(im.motionManager&&im.motionManager.state&&im.motionManager.state.currentGroup)||null;
          if(cg===name && waited>1500) break;
        }
        /* 再多等一点让曲线落定 */
        await w(1200);
        /* 冻结 */
        try{
          const q=(im.motionManager.queueManager._motions)||[];
          const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
          if(e&&e._motion&&!e._motion.__frozen){
            e._motion.__frozen=true;
            e._motion.doUpdateParameters=function(){ return false; };
          }
        }catch(e){}
        await w(400);
        /* 返回快照 */
        const vals=[]; for(let i=0;i<N;i++) vals.push(+c.getParameterValueByIndex(i).toFixed(4));
        const cg=(im.motionManager&&im.motionManager.state&&im.motionManager.state.currentGroup)||null;
        return {group:name, curGroup:cg, waited:waited, vals:vals};
      };

      /* 关键：直接从 idle9 切 idle2（不经过 idle，模拟用户描述） */
      const A=await playWait('idle9', 12000);
      const B=await playWait('idle2', 12000);

      /* 差异：哪些参数在 idle2 里的值**恰好等于** idle9 的值 */
      const held=[], changed=[];
      for(let i=0;i<N;i++){
        const va=A.vals[i], vb=B.vals[i];
        if(Math.abs(va-vb)<1e-4){
          if(Math.abs(va)>0.01) held.push({idx:i, id:String(ids[i]||''), val:va});
        } else {
          changed.push({idx:i, id:String(ids[i]||''), from:va, to:vb,
                        delta:+Math.abs(va-vb).toFixed(3)});
        }
      }

      return {N:N, A:{group:A.group, cur:A.curGroup, waited:A.waited},
              B:{group:B.group, cur:B.curGroup, waited:B.waited},
              heldNonZero:held.length, held:held.slice(0,60),
              changedCount:changed.length,
              changedTop:changed.sort((x,y)=>y.delta-x.delta).slice(0,20)};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("播放状态确认（避免上一版「截图没更新」的问题）")
    print("=" * 90)
    print(f"  A: 请求={r['A']['group']} 实际={r['A']['cur']} 等待={r['A']['waited']}ms")
    print(f"  B: 请求={r['B']['group']} 实际={r['B']['cur']} 等待={r['B']['waited']}ms")
    ok_state = (r['A']['cur'] == 'idle9' and r['B']['cur'] == 'idle2')
    print(f"  {'✅ 两组都正确切换' if ok_state else '⚠️ 组未正确切换，数据可能不准'}")

    print("\n" + "=" * 90)
    print(f"idle9 → idle2 之后，参数状态")
    print("=" * 90)
    print(f"  总参数 {r['N']}")
    print(f"  **没变（= 保持了 idle9 的值）且非零**: {r['heldNonZero']} 个")
    print(f"  变了: {r['changedCount']} 个")

    print("\n【保持下来的非零参数（这些就是「残留」）】")
    for h in (r.get("held") or [])[:40]:
        print(f"  {h['id']:<20}(idx={h['idx']:<4}) 保持值 = {h['val']}")

    print("\n【变化最大的 20 个】")
    for c in (r.get("changedTop") or []):
        print(f"  {c['id']:<20}(idx={c['idx']:<4}) {c['from']} → {c['to']}  Δ{c['delta']}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())