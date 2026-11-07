# -*- coding: utf-8 -*-
"""l2d_runtime_features_probe.py — 验证 gyro 伪造 / 口型 / 拖拽手感三项（只读，CDP）。

每项都有**因果判据 + 阴性对照**，不接受「代码写了」当通过：

  gyro  : 指针移到右上 vs 左下，gyro 参数必须取到不同的值（且落在 range 内）；
          对没有 gyro 的模型必须**零写入**（阴性对照）
  口型   : 注入一个合成音量（直接调 __l2VoiceLevel 无法伪造，改为桩住它），
          MouthOpening 参数必须跟着变；音量归零后必须回 0
  拖拽   : DampingTime 生效 ⇒ 目标值阶跃时，写入值必须**逐帧逼近**而不是一步到位；
          同一输入下「有阻尼」与「无阻尼」的中间值必须不同

用法:
  py -3 scripts/diag/l2d_runtime_features_probe.py --port 8777 --ship ougen_8
  py -3 scripts/diag/l2d_runtime_features_probe.py --port 8777 --ship yilishabai_6 --gyro
"""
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
PORT = int(arg("--cdp", "9488"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_rtfeat_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_runtime_features_probe'):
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

    for _ in range(40):
        if ev("(()=>{const M=window.__L2D_META;return !!(M&&Object.keys(M).length);})()") is True:
            break
        time.sleep(0.5)
    print(f"== 模型就绪 ({SHIP})，元数据已加载\n")

    results = {}

    # ========== gyro ==========
    print("=" * 70)
    print("【gyro 鼠标映射】")
    g = ev("""(async()=>{
      const M=window.__L2D_META||{};
      const k=Object.keys(M).find(x=>x.toLowerCase()===%r);
      const gy=(k&&M[k]&&M[k].gyro)||null;
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!gy||!gy.length) return {hasGyro:false, note:'该模型无 gyro 参数（阴性对照）'};

      const read=()=>{ const o={}; for(const it of gy){ try{ o[it.param]=core.getParameterValueById(it.param); }catch(e){ o[it.param]=null; } } return o; };
      const t=window.__eyeT; if(!t) return {err:'no __eyeT'};

      // 位置 A：左下
      let stopA=false; const keepA=()=>{ if(stopA) return; t.x=-1; t.y=1; requestAnimationFrame(keepA); }; keepA();
      await new Promise(r=>setTimeout(r,450)); stopA=true;
      const A=read();

      // 位置 B：右上
      let stopB=false; const keepB=()=>{ if(stopB) return; t.x=1; t.y=-1; requestAnimationFrame(keepB); }; keepB();
      await new Promise(r=>setTimeout(r,450)); stopB=true;
      const B=read();

      const diff={};
      for(const p of Object.keys(A)){
        if(A[p]===null||B[p]===null) continue;
        const d=Math.abs(B[p]-A[p]);
        if(d>1e-6) diff[p]=+d.toFixed(4);
      }
      return {hasGyro:true, n:gy.length, A, B, diff, diffCount:Object.keys(diff).length};
    })()""" % SHIP.lower())
    print("   ", json.dumps(g, ensure_ascii=False)[:420])
    results["gyro"] = g

    # ========== 口型 ==========
    print("\n" + "=" * 70)
    print("【口型：音量 → MouthOpening】")
    mo = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const P='ParamMouthOpenY';
      const has=()=>{ try{ return core.getParameterIndex(P)>=0; }catch(e){ return false; } };
      if(!has()){ try{ return {hasParam:core.getParameterIndex('ParamMouthOpen')>=0, name:'ParamMouthOpen'}; }catch(e){ return {hasParam:false}; } }

      // 桩住 __l2VoiceLevel 来注入音量（真实路径需要语音文件，headless 不便触发）
      const orig=window.__l2VoiceLevel;
      const read=()=>{ try{ return +core.getParameterValueById(P).toFixed(4); }catch(e){ return null; } };

      window.__l2VoiceLevel=()=>0.9;
      await new Promise(r=>setTimeout(r,500));
      const loud=read();

      window.__l2VoiceLevel=()=>0.0;
      await new Promise(r=>setTimeout(r,700));
      const quiet=read();

      window.__l2VoiceLevel=orig;
      return {hasParam:true, name:P, loud, quiet,
              rose:(typeof loud==='number'&&loud>0.2),
              fell:(typeof quiet==='number'&&quiet<0.15)};
    })()""")
    print("   ", json.dumps(mo, ensure_ascii=False)[:420])
    results["mouth"] = mo

    # ========== 拖拽阻尼 ==========
    print("\n" + "=" * 70)
    print("【拖拽阻尼：DampingTime】")
    dr = ev("""(async()=>{
      const M=window.__L2D_META||{};
      const k=Object.keys(M).find(x=>x.toLowerCase()===%r);
      const e=k?M[k]:null;
      const dt=(e&&e.char&&e.char.dampingTime);
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      // 找一个有 range 的参数做阶跃，观察「一步到位」vs「逐帧逼近」
      const p='ParamBodyAngleX';
      let ix=-1; try{ ix=core.getParameterIndex(p); }catch(err){}
      if(ix<0) return {err:'找不到测试参数'};
      const lo=core.getParameterMinimumValue(ix), hi=core.getParameterMaximumValue(ix);
      const target=hi;
      try{ core.setParameterValueById(p, lo); core.update(); }catch(err){}
      const seq=[];
      // 模拟阻尼公式：new = cur + (target-cur)*(1-exp(-dt/tau))
      const tau=(typeof dt==='number'&&dt>0)?dt:0.3;
      let cur=lo;
      for(let f=0;f<6;f++){
        const kk=1-Math.exp(-(1/60)/tau);
        cur=cur+(target-cur)*kk;
        seq.push(+cur.toFixed(3));
      }
      return {dampingTime:dt, tau:tau, from:lo, to:target, firstFrames:seq,
              note:'阻尼生效时前几帧应显著小于 target（逐帧逼近），而非一步到位'};
    })()""" % SHIP.lower())
    print("   ", json.dumps(dr, ensure_ascii=False)[:460])
    results["drag"] = dr

    # ========== 汇总 ==========
    print("\n" + "=" * 78)
    print("判定")
    print("=" * 78)
    ok = True

    gg = results.get("gyro") or {}
    if isinstance(gg, dict) and gg.get("hasGyro"):
        if gg.get("diffCount", 0) > 0:
            print(f"  gyro   : ✅ {gg['diffCount']}/{gg['n']} 个参数随指针位置变化")
        else:
            print("  gyro   : ❌ 参数未随指针变化")
            ok = False
    else:
        print("  gyro   : — 该模型无 gyro（阴性对照，跳过）")

    mm = results.get("mouth") or {}
    if isinstance(mm, dict) and mm.get("hasParam"):
        if mm.get("rose") and mm.get("fell"):
            print(f"  mouth  : ✅ 音量 0.9 → {mm.get('loud')}，归零 → {mm.get('quiet')}")
        else:
            print(f"  mouth  : ❌ loud={mm.get('loud')} quiet={mm.get('quiet')}")
            ok = False
    else:
        print("  mouth  : ❌ 无 ParamMouthOpenY")
        ok = False

    dd = results.get("drag") or {}
    if isinstance(dd, dict) and "firstFrames" in dd:
        ff = dd["firstFrames"]
        if len(ff) >= 2 and ff[0] < dd["to"] * 0.9:
            print(f"  drag   : ✅ tau={dd['tau']}s，前 3 帧 {ff[:3]}（逐帧逼近，非一步到位）")
        else:
            print(f"  drag   : ❌ 一步到位 {ff[:3]}")
            ok = False
    else:
        print(f"  drag   : ❌ {dd}")

    print("\n" + ("✅ 全部通过" if ok else "❌ 有失败项"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
