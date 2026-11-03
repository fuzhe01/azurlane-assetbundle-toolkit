# -*- coding: utf-8 -*-
"""l2d_silk_combo_truth.py — 精确验证「丝袜大腿on + 屁股丝袜off」这个组合（只读，CDP）。

用户原话：「动作 touch_drag1/2/3 固定播放『丝袜大腿on + 屁股丝袜off』的动画」

`Stock1` 中文名 = 「屁股丝袜on」，`Stock2` = 「全丝袜off」
⇒ 用户说的「丝袜大腿on」可能指 **Part136 丝袜大腿** 可见，
   「屁股丝袜off」= `Stock1=0`（屁股丝袜关闭）

关键：实测 idle 态下：
  Part136 丝袜大腿  [562,563,564,568]  → **4/4 全可见**
  Part137 全光腿    [569,570,571]      → **0/3 全隐藏**

⇒ 这正是用户描述的状态！而且**9 个参数都改不动它们** ⇒ 说明状态由别的东西固定。

本脚本查：这 7 个 drawable 的 opacity **到底由什么决定**：
  ① 它们的 **parentPartIndices 指向的 part** 的 opacity 是多少
  ② 直接改 **part opacity**（不走参数）能否改变
  ③ 在 touch_drag1 播放中，这些件与 idle 是否相同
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

SILK_THIGH = [562, 563, 564, 568]   # Part136 丝袜大腿
BARE_LEG = [569, 570, 571]          # Part137 全光腿


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10089"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkcombo_{PORT}")


def main():
    ps = "$ErrorActionPreference='SilentlyContinue';Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | Where-Object { $_.CommandLine -like '*%s*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE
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
    time.sleep(3.0)
    print(f"== 模型就绪 ({SHIP})\n")

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const im=a.stage.children[0].internalModel;
      const THIGH=__THIGH__; const BARE=__BARE__;

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const POP=(pi)=>{ try{
        if(typeof c.getPartOpacityByIndex==='function') return +Number(c.getPartOpacityByIndex(pi)).toFixed(3);
      }catch(e){} return null; };
      let parent=null;
      try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];

      const snap=(tag)=>{
        const thigh=THIGH.map(i=>({i:i, op:OP(i), part:(parent&&parent[i]>=0)?pids[parent[i]]:'?'}));
        const bare=BARE.map(i=>({i:i, op:OP(i), part:(parent&&parent[i]>=0)?pids[parent[i]]:'?'}));
        // 这两个 part 的 opacity
        const partOp={};
        for(const nm of ['Part136','Part137']){
          const pi=pids.indexOf(nm);
          if(pi>=0) partOp[nm]=POP(pi);
        }
        return {tag:tag, thigh:thigh, bare:bare, partOp:partOp,
                cg:(im.motionManager.state&&im.motionManager.state.currentGroup)||null};
      };

      const freeze=async()=>{
        try{
          const q=(im.motionManager.queueManager._motions)||[];
          const e=q.find(x=>x&&x._motion&&!x._finished)||q[q.length-1];
          if(e&&e._motion&&!e._motion.__frozen){
            e._motion.__frozen=true;
            e._motion.doUpdateParameters=function(){ return false; };
          }
        }catch(e){}
        await w(300);
      };

      const out=[];
      // idle
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3200); await freeze();
      out.push(snap('idle'));

      // touch_drag1
      try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){}
      await w(2600); await freeze();
      out.push(snap('touch_drag1'));

      // idle9（对照组，已知是臀部特写）
      try{ window.__l2play&&window.__l2play('idle9'); }catch(e){}
      await w(3200); await freeze();
      out.push(snap('idle9'));

      // 回 idle
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3200); await freeze();
      out.push(snap('回到idle'));

      /* ===== 关键实验：直接改 Part136/137 的 opacity ===== */
      const before=snap('改part前');
      const pi136=pids.indexOf('Part136'), pi137=pids.indexOf('Part137');
      let partTest=null;
      if(pi136>=0 && pi137>=0){
        try{
          c.setPartOpacityByIndex(pi136, 0);
          c.setPartOpacityByIndex(pi137, 1);
          c.update();
          partTest=snap('改后：136=0,137=1');
        }catch(e){ partTest={err:String(e).slice(0,80)}; }
        // 还原
        try{ c.setPartOpacityByIndex(pi136, 1); c.setPartOpacityByIndex(pi137, 0); c.update(); }catch(e){}
      }

      return {seq:out, partTest:partTest, before:before,
              partIdx:{p136:pi136, p137:pi137},
              totalParams:c.getParameterCount()};
    })()""".replace("__THIGH__", json.dumps(SILK_THIGH)).replace("__BARE__", json.dumps(BARE_LEG)))

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 94)
    print("丝袜大腿(Part136) vs 全光腿(Part137) 在各状态下")
    print("=" * 94)
    for s in (r.get("seq") or []):
        print(f"\n  [{s['tag']}]  动作={s['cg']}  部件opacity={json.dumps(s.get('partOp'), ensure_ascii=False)}")
        print(f"    丝袜大腿: " + "  ".join(f"d{x['i']}={x['op']}" for x in s["thigh"]))
        print(f"    全光腿  : " + "  ".join(f"d{x['i']}={x['op']}" for x in s["bare"]))

    print("\n" + "=" * 94)
    print("关键实验：直接改 Part136/137 的 opacity 能否改变 drawable")
    print("=" * 94)
    pt = r.get("partTest") or {}
    if pt.get("err"):
        print(f"  !! {pt['err']}")
    else:
        print(f"  改动前: 丝袜大腿={[x['op'] for x in pt['thigh']]}  全光腿={[x['op'] for x in pt['bare']]}")
        print(f"  改动后: 丝袜大腿={[x['op'] for x in pt['thigh']]}  全光腿={[x['op'] for x in pt['bare']]}")
        changed_thigh = [x['op'] for x in pt['thigh']] != [x['op'] for x in (r.get("before") or {}).get('thigh', [])]
        print(f"  ⇒ {'✅ Part opacity 能控制 drawable' if changed_thigh else '❌ Part opacity **不能**控制'}")

    print("\n" + "=" * 94)
    print("判定")
    print("=" * 94)
    seq = {s["tag"]: s for s in (r.get("seq") or [])}
    idle = seq.get("idle") or {}
    drag = seq.get("touch_drag1") or {}
    i_thigh = [x["op"] for x in idle.get("thigh") or []]
    d_thigh = [x["op"] for x in drag.get("thigh") or []]
    i_bare = [x["op"] for x in idle.get("bare") or []]
    d_bare = [x["op"] for x in drag.get("bare") or []]

    print(f"  idle:        丝袜大腿={i_thigh}  全光腿={i_bare}")
    print(f"  touch_drag1: 丝袜大腿={d_thigh}  全光腿={d_bare}")
    same = (i_thigh == d_thigh and i_bare == d_bare)
    print(f"\n  {'❌ **两者完全相同** ⇒ 确认「固定播放」' if same else '✅ 两者不同'}")
    if same:
        print(f"     · idle 态下：丝袜大腿全可见、全光腿全隐藏")
        print(f"     · 播 touch_drag1 时：**完全相同**")
        print(f"     ⇒ **这两个部件在动作播放时不切换** ⇒ 用户看到的就是固定形态")
        print(f"     ⇒ 且 9 个参数都改不动它们 ⇒ 需查它们的 opacity 由什么决定")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())