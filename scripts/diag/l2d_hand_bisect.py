# -*- coding: utf-8 -*-
"""l2d_hand_bisect.py — 用二分法定位「让 39/40/41 恢复」的参数组（只读，CDP）。

上一版结论：
  · 全部参数归位 idle ⇒ **5/5 恢复**（确定是参数层问题，不是 moc3）
  · 手相关 8 个参数归位 ⇒ **0/5**（不是手参数）
  · Param163 归位 ⇒ **2/5**（38 与 337）

本版用**二分法**：把「mail≠idle 的全部参数」按索引二分，
每次归位一半，看能否恢复 39/40/41，逐步缩小到少数几个参数。

判据：只看 39/40/41（38/337 已由 Param163 解释）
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

TARGETS = [39, 40, 41]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9911"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_handbis_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hand_bisect'):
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

    def ev(expr, timeout=900):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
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
      const T=__TARGETS__;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));
      const recovered=(ops)=>ops.filter(o=>o!==null&&o>0.1).length;

      /* 采集两条基线 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));

      try{ window.__l2play&&window.__l2play('mail'); }catch(e){}
      await w(2500);
      try{
        const q=(im.motionManager.queueManager._motions)||[];
        const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
        if(e&&e._motion&&!e._motion.__frozen){
          e._motion.__frozen=true;
          e._motion.doUpdateParameters=function(){ return false; };
        }
      }catch(e){}
      await w(300);
      const mailVals=[]; for(let i=0;i<N;i++) mailVals.push(c.getParameterValueByIndex(i));

      /* 候选集：mail≠idle 的参数下标 */
      const cand=[];
      for(let i=0;i<N;i++) if(Math.abs(mailVals[i]-idleVals[i])>1e-4) cand.push(i);

      const restoreMail=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, mailVals[i]); c.update(); };

      /* 测试：归位 cand 的一个子集，看 39/40/41 恢复几个 */
      const testSubset=(subset)=>{
        restoreMail();
        for(const i of subset) c.setParameterValueByIndex(i, idleVals[i]);
        c.update();
        return recovered(opT());
      };

      const log=[];
      log.push({tag:'基线(mail)', rec:recovered(opT())});
      restoreMail();
      log.push({tag:'全部候选归位', rec:testSubset(cand)});

      /* 二分：找「必须包含」的最小子集 */
      let cur=cand.slice();
      let curRec=testSubset(cur);
      log.push({tag:`初始 {n=${cur.length}}`, rec:curRec});
      if(curRec===0){
        restoreMail();
        return {N:N, candCount:cand.length, log:log,
                idsOfCand:null, found:'全部候选归位也恢复不了 ⇒ 参数层之外'};
      }

      /* 迭代式二分：每次砍一半，若剩余仍能恢复则保留 */
      let iter=0;
      while(cur.length>1 && iter<20){
        iter++;
        const half=Math.floor(cur.length/2);
        const A=cur.slice(0,half), B=cur.slice(half);
        const ra=testSubset(A);
        if(ra>0){ cur=A; curRec=ra; log.push({tag:`取前 {n=${A.length}}`, rec:ra}); continue; }
        const rb=testSubset(B);
        if(rb>0){ cur=B; curRec=rb; log.push({tag:`取后 {n=${B.length}}`, rec:rb}); continue; }
        log.push({tag:`两半都恢复不了（长度 ${cur.length}）⇒ 需组合`, rec:0});
        break;
      }

      restoreMail();
      const names=cur.map(i=>({idx:i, id:String(ids[i]||('Param'+i)),
                               mail:+mailVals[i].toFixed(3), idle:+idleVals[i].toFixed(3)}));
      return {N:N, candCount:cand.length, log:log, finalSetSize:cur.length,
              finalRecovered:testSubset(cur), names:names,
              finalOps:opT().map(o=>o===null?null:+o.toFixed(2))};
    })()""".replace("__TARGETS__", json.dumps(TARGETS)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 90)
    print("二分过程")
    print("=" * 90)
    for e in r.get("log") or []:
        print(f"  {e['tag']:<34}恢复 {e['rec']}/{len(TARGETS)}")

    if r.get("found"):
        print(f"\n  ⚠️ {r['found']}")
        ws.close()
        return 0

    print("\n" + "=" * 90)
    print(f"最终定位：{r.get('finalSetSize')} 个参数（能恢复 {r.get('finalRecovered')}/3）")
    print("=" * 90)
    for n in r.get("names") or []:
        print(f"    {n['id']:<24}(idx={n['idx']:<4}) mail={n['mail']} → idle={n['idle']}")
    print(f"\n  最终 opacity: {r.get('finalOps')}")
    print(f"  候选总数 {r.get('candCount')}（mail≠idle 的参数）")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())