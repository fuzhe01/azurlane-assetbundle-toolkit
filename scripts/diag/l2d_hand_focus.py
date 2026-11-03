# -*- coding: utf-8 -*-
"""l2d_hand_focus.py — 聚焦测「名字含 Hand/手」的参数（只读，CDP）。

上一版（`l2d_hand_forensics2.py`）报 **90 个命中** ⇒ 判据失效，不能采信。
可能原因：
  · `c.update()` 会重算 physics/pose，我「恢复 base 再改一个」的顺序会让中间态泄漏
  · 或者 drawable opacity 由**多个参数共同**决定，改任何一个都能碰巧让结果过阈值
  · 或者 39/40/41 的 opacity 是**动画中**的值，冻结时机不对

本版换策略：**不逐个参数扫**，而是
  ① 直接看 mail vs idle 的「手相关参数」差值（名字含 Hand/手/arm）
  ② 对这些参数，**一次性全部归位**到 idle 值，看 5 个是否全恢复
  ③ 阴性对照：只归位 Param163（已知只能恢复 2 个），确认判据能区分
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

TARGETS = [38, 39, 40, 41, 337]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9900"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_handfocus_{PORT}")


def main():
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

    def ev(expr, timeout=600):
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

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));

      /* 1) idle 基线 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));
      const idleOps=opT();

      /* 2) mail 基线 + 冻结 */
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
      const mailOps=opT();

      /* 3) 找「手相关」参数：名字含 Hand/hand/手/arm/Arm，或中文名含手 */
      const handIdx=[];
      for(let i=0;i<N;i++){
        const nm=String(ids[i]||'');
        if(/hand|arm|shou|beimian|Beimian/i.test(nm)) handIdx.push({i:i, id:nm});
      }

      /* 4) 一次性把手相关参数全部归位到 idle 值 */
      const restoreMail=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, mailVals[i]); c.update(); };
      restoreMail();
      const step=[];

      // 4a: 只归位 Param163（阴性基准，已知恢复 2）
      restoreMail();
      const i163=c.getParameterIndex('Param163');
      if(i163>=0){ c.setParameterValueByIndex(i163, idleVals[i163]); c.update(); }
      step.push({tag:'只归位 Param163', ops:opT()});

      // 4b: 归位全部手相关参数
      restoreMail();
      for(const h of handIdx) c.setParameterValueByIndex(h.i, idleVals[h.i]);
      c.update();
      step.push({tag:'归位全部手相关参数', ops:opT()});

      // 4c: 手相关 + Param163
      restoreMail();
      for(const h of handIdx) c.setParameterValueByIndex(h.i, idleVals[h.i]);
      if(i163>=0) c.setParameterValueByIndex(i163, idleVals[i163]);
      c.update();
      step.push({tag:'手相关 + Param163', ops:opT()});

      // 4d: 全部参数归位（上界，应该 100% 恢复）
      restoreMail();
      for(let i=0;i<N;i++) c.setParameterValueByIndex(i, idleVals[i]);
      c.update();
      step.push({tag:'全部参数归位（上界）', ops:opT()});

      restoreMail();

      /* 5) 手相关参数在 mail vs idle 的差 */
      const handDiff=handIdx.filter(h=>Math.abs(mailVals[h.i]-idleVals[h.i])>1e-4)
        .map(h=>({id:h.id, mail:+mailVals[h.i].toFixed(3), idle:+idleVals[h.i].toFixed(3)}));

      return {N:N, idleOps:idleOps.map(o=>o===null?null:+o.toFixed(2)),
              mailOps:mailOps.map(o=>o===null?null:+o.toFixed(2)),
              handParamCount:handIdx.length,
              handParamList:handIdx.map(h=>h.id),
              handDiff:handDiff,
              steps:step.map(s=>({tag:s.tag, ops:s.ops.map(o=>o===null?null:+o.toFixed(2))}))};
    })()""".replace("__TARGETS__", json.dumps(TARGETS)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 88)
    print("基线")
    print("=" * 88)
    print(f"  idle : {r.get('idleOps')}")
    print(f"  mail : {r.get('mailOps')}")

    print(f"\n  名字含 Hand/arm/Beimian 的参数：{r.get('handParamCount')} 个")
    print(f"    {r.get('handParamList')}")
    print(f"\n  其中 mail≠idle 的：{len(r.get('handDiff') or [])} 个")
    for d in r.get("handDiff") or []:
        print(f"    {d['id']:<24} mail={d['mail']} → idle={d['idle']}")

    print("\n" + "=" * 88)
    print("归位试验（目标 5 个 drawable 的 opacity）")
    print("=" * 88)
    print(f"{'试验':<28}{'opacity':<34}{'恢复数'}")
    print("-" * 88)
    for s in r.get("steps") or []:
        ops = s.get("ops") or []
        rec = sum(1 for o in ops if o is not None and o > 0.1)
        print(f"{s['tag']:<28}{str(ops):<34}{rec}/{len(ops)}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    steps = {s["tag"]: s for s in (r.get("steps") or [])}
    def rec_of(tag):
        ops = (steps.get(tag) or {}).get("ops") or []
        return sum(1 for o in ops if o is not None and o > 0.1)

    print(f"  只归位 Param163      : 恢复 {rec_of('只归位 Param163')}/5（已知基准=2）")
    print(f"  归位全部手相关参数   : 恢复 {rec_of('归位全部手相关参数')}/5")
    print(f"  手相关 + Param163    : 恢复 {rec_of('手相关 + Param163')}/5")
    print(f"  全部参数归位（上界） : 恢复 {rec_of('全部参数归位（上界）')}/5")

    if rec_of('全部参数归位（上界）') < 5:
        print("\n  ⚠️ **连「全部参数归位」都恢复不了 5 个** ⇒ 说明 mail 的隐藏不只是参数")
        print("     ⇒ 可能是 moc3 的 keyform（贴图/顶点切换），或 Part 级 opacity")
        print("     ⇒ 这是关键结论：参数层无法解释，需查 moc3")
    elif rec_of('手相关 + Param163') == 5:
        print("\n  ✅ 手相关参数 + Param163 即可完全恢复 ⇒ 根因就在这两类")
    else:
        print(f"\n  ⚠️ 手相关({rec_of('归位全部手相关参数')}) 不足，但全部归位能恢复"
              f" ⇒ 还有其它参数参与")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())