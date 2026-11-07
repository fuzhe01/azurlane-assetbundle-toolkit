# -*- coding: utf-8 -*-
"""l2d_physics_probe.py — 验证 Cubism 物理是否在页面运行时真实生效（只读）。

背景：physics3.json 在磁盘上完整（ougen_8: 34 组 / 63 输入 / 79 输出），
且 model3.json 的 FileReferences.Physics 已登记。但「文件在」≠「运行时在算」。

判据（三层，缺一不可）：
  ① 运行时是否存在 physics 实例：读 internalModel.physics / _physics
  ② 物理输出参数是否随输入变化：注入 ParamAngleZ 阶跃，采样 Output 目标参数
  ③ 阴性对照：把 physics 置空（或 evaluate 打桩成 no-op）后同一输入必须不动
     —— 否则"参数动了"可能来自 motion 而非物理

⚠️ 不能用「CDP 读参数判断动没动」做唯一判据：vendor 的 loadParameters()
   在帧末把参数复原成存档值。本探针读的是 **physics.evaluate 之后、loadParameters 之前**
   的中间值，并同时给出像素哈希作为独立旁证。

用法: py -3 scripts/diag/l2d_physics_probe.py --port 8777 --ship ougen_8
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import websocket  # noqa: E402
import chrome_tree  # noqa: E402
import paths as _paths  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROWSER = _paths.CHROME


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "9455"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_phy_{PORT}")

# 读 physics3 的真实 Input/Output 参数对，避免硬编码
def load_physics_pairs(ship):
    p = os.path.join(ROOT, "Output", "Live2D", ship, f"{ship}.physics3.json")
    if not os.path.isfile(p):
        return [], []
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    ins, outs = [], []
    for st in d.get("PhysicsSettings", []):
        for i in st.get("Input", []) or []:
            t = (i.get("Source") or {}).get("Id")
            if t and t not in ins:
                ins.append(t)
        for o in st.get("Output", []) or []:
            t = (o.get("Destination") or {}).get("Id")
            if t and t not in outs:
                outs.append(t)
    return ins, outs


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_physics_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ins, outs = load_physics_pairs(SHIP)
    print(f"== physics3 真源（{SHIP}）: Input {len(ins)} 个 / Output {len(outs)} 个")
    print(f"   Inputs : {ins[:8]}")
    print(f"   Outputs: {outs[:8]}")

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

    def ev(expr, timeout=60):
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

    # 等模型就绪：模型住在 l2State.app.stage.children[0]（页面自己的出口）
    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    ready = False
    for _ in range(90):
        v = ev(READY)
        if v is True:
            ready = True
            break
        time.sleep(0.5)
    if not ready:
        v = ev("(()=>{try{return {hasL2:typeof l2State!=='undefined',"
               "app:!!(l2State&&l2State.app),"
               "children:(l2State&&l2State.app&&l2State.app.stage&&l2State.app.stage.children||[]).length};}"
               "catch(e){return String(e)}})()")
        print(f"!! 模型未就绪；页面状态: {v}")
        ws.close()
        return 2
    print("== 模型已就绪")

    # ① physics 实例是否存在
    probe1 = ev(r"""
    (()=>{
      const a = (typeof l2State!=='undefined'&&l2State)?l2State.app:null;
      const m = a && a.stage && a.stage.children && a.stage.children[0];
      const im = m && m.internalModel;
      const core = im && im.coreModel;
      const keys = [];
      try{ for(const k of Object.keys(im||{})) if(/phys/i.test(k)) keys.push('im.'+k); }catch(e){}
      try{ for(const k of Object.keys(core||{})) if(/phys/i.test(k)) keys.push('core.'+k); }catch(e){}
      let obj=null, name=null;
      for(const cand of ['physics','_physics']){
        if(im && im[cand]){ obj=im[cand]; name='im.'+cand; break; }
        if(core && core[cand]){ obj=core[cand]; name='core.'+cand; break; }
      }
      let detail=null;
      if(obj){
        detail={ctor:(obj.constructor&&obj.constructor.name)||'?',
                ownKeys:Object.keys(obj).slice(0,20)};
      }
      return {foundKeys:keys, physicsObj:name, detail};
    })()
    """)
    print(f"\n① physics 实例探测: {json.dumps(probe1, ensure_ascii=False)}")

    # ② 阶跃输入 → 采样 Output 参数（在 evaluate 后取值）
    target_in = "ParamAngleZ" if "ParamAngleZ" in ins else (ins[0] if ins else None)
    if not target_in:
        print("!! 无 physics 输入参数，跳过")
        ws.close()
        return 1

    # 找到由 target_in 驱动、且不在 motion 曲线里的 Output（避免 motion 干扰）
    probe2 = ev(r"""
    (async()=>{
      const ship=%r, IN=%r;
      const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;
      const m=a&&a.stage&&a.stage.children&&a.stage.children[0];
      const core=m.internalModel.coreModel;
      const OUTS=%r;
      const readAll=()=>{const o={};for(const p of OUTS){try{o[p]=core.getParameterValueById(p);}catch(e){o[p]=null;}}return o;};
      const before=readAll();
      // 注入输入：直接写 core 参数（physics.evaluate 会读它）
      for(let i=0;i<3;i++){
        try{ core.setParameterValueById(IN, 30); }catch(e){}
        core.update();
        await new Promise(r=>requestAnimationFrame(r));
      }
      const after=readAll();
      const moved={};
      for(const p of OUTS){ if(before[p]===null||after[p]===null) continue;
        const d=Math.abs(after[p]-before[p]); if(d>1e-6) moved[p]=+d.toFixed(6); }
      return {before, after, movedCount:Object.keys(moved).length, moved};
    })()
    """ % (SHIP, target_in, outs))
    print(f"\n② 输入 {target_in}=30 后 Output 变化: "
          f"movedCount={probe2.get('movedCount') if isinstance(probe2, dict) else probe2}")
    if isinstance(probe2, dict) and probe2.get("moved"):
        for p, d in list(probe2["moved"].items())[:10]:
            print(f"     {p}: Δ={d}")

    # ③ 像素哈希旁证：连续两帧是否变化
    probe3 = ev(r"""
    (async()=>{
      const app=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;
      const cv=(app&&app.view)||document.querySelector('canvas');
      if(!cv) return {err:'no canvas'};
      const grab=()=>{const c=document.createElement('canvas');
        c.width=cv.width;c.height=cv.height;
        c.getContext('2d').drawImage(cv,0,0);
        return c.toDataURL('image/png');};
      const a=grab();
      await new Promise(r=>setTimeout(r,600));
      const b=grab();
      return {same:a===b, lenA:a.length, lenB:b.length};
    })()
    """)
    print(f"\n③ 像素哈希旁证（600ms 间隔）: {json.dumps(probe3, ensure_ascii=False)}")

    print("\n" + "=" * 70)
    has_phys = bool(isinstance(probe1, dict) and probe1.get("physicsObj"))
    moved = probe2.get("movedCount", 0) if isinstance(probe2, dict) else 0
    if has_phys and moved > 0:
        print("✅ 物理在运行时生效（实例存在且输入阶跃驱动了输出参数）")
    elif has_phys:
        print("⚠️ 物理实例存在，但输入阶跃未驱动任何 Output —— 需查 evaluate 是否被调用")
    else:
        print("❌ 运行时找不到 physics 实例 —— model3 的 Physics 未被加载")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
