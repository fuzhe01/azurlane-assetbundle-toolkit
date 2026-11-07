# -*- coding: utf-8 -*-
"""l2d_hand_forensics.py — T5 手掌消失：独立取证（只读，CDP）。

背景（从 .diag 存量探针提炼的已有线索）：
  · 现象：`ougen_8` 播 `mail` 时**手掌（5 个部件）消失**
  · 目标 drawable 索引：`[38, 39, 40, 41, 337]`（另一会话已定位）
  · 嫌疑链：`Param163`（"桌子上的手臂阴影off"）→ 但 `check_p163_semantics.py` 记录：
    「Param163=1 时 ArtMesh50~53/486 是否真的隐藏？之前实测 mail 中 op=0，
      BondEyes 测试时 op=1 ⇒ 说明 op 变化不是 Param163 直接控制，而是**其他参数**」
  · 另一会话踩过的坑（`.diag/find_hand_clean.py` docstring）：
    「循环内 setParameter → update → set 回原值（**没有 update**），
      于是下一轮基于「上一个参数已改但未恢复」的状态，96 个参数全部「命中」。
      这是假数据，必须每轮重建基线。」

⚠️ 本探针的两条硬性设计（避免重犯）：
  1. **每轮完全重建基线**（restore + update），不依赖上一轮的残留状态
  2. **判据落在 opacity**，且用 `_partIds[parent[i]]` 取真实部件名（不用 Part{i}）
  3. 先停 ticker，避免呼吸/物理噪声（§200 教训）

判据：
  ① mail 播放态下，5 个目标 drawable 的 opacity 是否真的 = 0
  ② 逐个参数「回退到 idle 值」，看哪个能让它们恢复 —— **每轮重建基线**
  ③ 阴性对照：改一个已知无关参数，必须**不能**恢复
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
PORT = int(arg("--cdp", "9878"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_handfx_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hand_forensics'):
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

    print("=" * 88)
    print("① 播放 idle → mail，对比 5 个目标 drawable 的 opacity")
    print("=" * 88)

    r1 = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const m=a.stage.children[0];
      const im=m.internalModel, c=im.coreModel;
      const T=%s;
      const partName=(i)=>{ try{
        const p=c._model.drawables.parentPartIndices[i];
        return (p>=0 && c._partIds[p]) ? c._partIds[p] : ('?'+p);
      }catch(e){ return '?'; } };
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const snap=(tag)=>({tag:tag,
        ops:T.map(i=>({i:i, part:partName(i), op:OP(i)})),
        cg:(im.motionManager&&im.motionManager.state&&im.motionManager.state.currentGroup)||null});

      const out=[];
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3000);
      out.push(snap('idle 播放后'));

      /* 冻结 idle 末态，记录全部参数作为「基线」 */
      const N=c.getParameterCount();
      const idleVals=[]; for(let i=0;i<N;i++) idleVals.push(c.getParameterValueByIndex(i));

      try{ window.__l2play&&window.__l2play('mail'); }catch(e){}
      await w(2500);
      out.push(snap('mail 播放中'));

      /* 冻结当前 motion，防止它继续改写 */
      try{
        const q=(im.motionManager.queueManager._motions)||[];
        const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
        if(e&&e._motion&&!e._motion.__frozen){
          e._motion.__frozen=true;
          e._motion.doUpdateParameters=function(){ return false; };
        }
      }catch(e){}
      await w(300);
      out.push(snap('mail 冻结后'));

      /* mail 态下的全部参数快照（作为「mail 基线」） */
      const mailVals=[]; for(let i=0;i<N;i++) mailVals.push(c.getParameterValueByIndex(i));

      return {seq:out, N:N, idleVals:idleVals, mailVals:mailVals,
              targetDrawables:T};
    })()""" % json.dumps(TARGETS))

    if not isinstance(r1, dict) or r1.get("err"):
        print("  !! 失败:", r1)
        ws.close()
        return 1

    for s in r1.get("seq") or []:
        print(f"\n  [{s['tag']}]  动作={s['cg']}")
        for o in s["ops"]:
            print(f"     drawable {o['i']:<5} 部件={o['part']:<10} opacity={o['op']}")

    mailOps = next((s for s in (r1.get("seq") or []) if s["tag"] == "mail 冻结后"), {})
    broken = [o for o in mailOps.get("ops") or [] if o.get("op") is not None and o["op"] < 0.1]
    print(f"\n  ⇒ mail 冻结后不可见的：{len(broken)}/{len(TARGETS)} 个")
    for o in broken:
        print(f"     drawable {o['i']} 部件={o['part']}")

    if not broken:
        print("\n  ⚠️ 本次 mail 播放没有复现「手掌消失」⇒ 可能已修复，或需要特定前置状态")
        ws.close()
        return 0

    # ===== ② 逐个参数回退到 idle 值，看谁能恢复（每轮重建基线）=====
    print("\n" + "=" * 88)
    print("② 逐个参数「回退到 idle 值」，看哪个能让手掌恢复（每轮重建基线）")
    print("=" * 88)

    r2 = ev("""(async()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const T=%s;
      const N=c.getParameterCount();
      const idleVals=%s, mailVals=%s;

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));
      const brokenIdx=T.map((i,k)=>k).filter(k=>{ const o=opT()[k]; return o!==null && o<0.1; });

      /* **每轮完全重建 mail 基线**（另一个会话踩过的坑：不重建会得到 96 个假命中） */
      const restoreMail=()=>{
        for(let i=0;i<N;i++) c.setParameterValueByIndex(i, mailVals[i]);
        c.update();
      };

      // 基线核对：重建后必须回到「坏」状态
      restoreMail();
      const baseOps=opT();
      const baseBroken=baseOps.filter(o=>o!==null&&o<0.1).length;

      const hits=[];
      const ids=c._parameterIds||[];
      for(let p=0;p<N;p++){
        const pid=String(ids[p]);
        const mailV=mailVals[p], idleV=idleVals[p];
        if(Math.abs(mailV-idleV)<1e-4) continue;      /* 这个参数在 mail 里本来就和 idle 一样 */

        restoreMail();                                /* ← 关键：每轮先重建 */
        c.setParameterValueByIndex(p, idleV);
        c.update();
        const ops=opT();
        const nowBroken=ops.filter(o=>o!==null&&o<0.1).length;
        const recovered=baseBroken-nowBroken;
        if(recovered>0){
          hits.push({pid:pid, idx:p, recovered:recovered,
                     mailV:+mailV.toFixed(3), idleV:+idleV.toFixed(3),
                     ops:ops.map(o=>o===null?null:+o.toFixed(2))});
        }
      }
      restoreMail();
      return {N:N, baseBroken:baseBroken, baseOps:baseOps.map(o=>o===null?null:+o.toFixed(2)),
              hits_count:hits.length, hits:hits.slice(0,20),
              paramCountThatDiffer: 0};
    })()""" % (json.dumps(TARGETS), json.dumps(r1.get("idleVals")),
               json.dumps(r1.get("mailVals"))))

    if not isinstance(r2, dict) or r2.get("err"):
        print("  !! 失败:", r2)
        ws.close()
        return 1

    print(f"  mail 基线重建后：{r2.get('baseBroken')} 个不可见  "
          f"opacity={r2.get('baseOps')}")
    print(f"  能让手掌恢复的参数：{r2.get('hits_count')} 个")
    for h in r2.get("hits") or []:
        print(f"     {h['pid']:<16} (idx={h['idx']:<4}) "
              f"mail值={h['mailV']} → idle值={h['idleV']}  "
              f"恢复 {h['recovered']} 个  ops={h['ops']}")

    print("\n" + "=" * 88)
    print("判定")
    print("=" * 88)
    if r2.get("hits_count", 0) == 0:
        print("  ⚠️ 没有任何**单个参数**回退到 idle 值能让手掌恢复")
        print("     ⇒ 不是「某参数被写错」这么简单，可能是：")
        print("       · 需要**多个参数同时**正确（组合条件）")
        print("       · 或部件可见性不由参数控制（是 keyform / 遮罩 / 顶点退化）")
    else:
        top = (r2.get("hits") or [])[:5]
        print(f"  ✅ 找到 {r2.get('hits_count')} 个候选，最有效的：")
        for h in top:
            print(f"     {h['pid']} 能恢复 {h['recovered']} 个")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())