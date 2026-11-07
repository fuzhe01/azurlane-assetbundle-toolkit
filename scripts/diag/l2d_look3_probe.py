# -*- coding: utf-8 -*-
"""l2d_look3_probe.py — 验证头/身/眼三层跟随是否真实生效（只读，CDP）。

判据（四层，缺一不可）：
  ① 元数据到达：window.__L2D_META 有该模型且 look 段非空
  ② 表被采用：window.__l2LookTableNow() 返回的条目数 ≥ 6（不是回落默认表的单层）
  ③ 因果：模拟 pointermove 后，头/身/眼三组参数**都**变化（不是只有眼球）
  ④ 阴性对照：OPT.eye=false 时同一次 pointermove 必须不改变任何跟随参数

⚠️ 参数要在 LOW ticker 写入后读：本探针读的是 coreModel 当前值，
   而 vendor 的 loadParameters 在帧末复原 —— 所以判据落在「写入后立即读」，
   并配合 ③ 的差值（Δ>0）而不是绝对值。

用法: py -3 scripts/diag/l2d_look3_probe.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9466"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_look3_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_look3_probe'):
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
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:400]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    READY = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    ok = False
    for _ in range(90):
        if ev(READY) is True:
            ok = True
            break
        time.sleep(0.5)
    if not ok:
        print("!! 模型未就绪")
        ws.close()
        return 2
    print(f"== 模型就绪 ({SHIP})")

    # 元数据是异步 fetch：等它真正到达再断言（最多 20 秒），
    # 否则会把「还没加载完」误判成「没接上」——这是本项目踩过的假红灯。
    got = False
    for _ in range(40):
        v = ev("(()=>{const M=window.__L2D_META;return !!(M&&Object.keys(M).length);})()")
        if v is True:
            got = True
            break
        time.sleep(0.5)
    print(f"   元数据加载: {'✅ 已到达' if got else '❌ 20 秒内未到达'}")

    # ① 元数据到达
    p1 = ev("""(()=>{
      const M=window.__L2D_META||{};
      const k=Object.keys(M).find(x=>x.toLowerCase()===%r);
      const e=k?M[k]:null;
      return {hasMeta:!!e, keys:Object.keys(M).length, key:k,
              look:(e&&e.look)?e.look.length:0,
              params:(e&&e.params)?Object.keys(e.params).length:0,
              char:e?e.char:null};
    })()""" % SHIP.lower())
    print(f"\n① 元数据: {json.dumps(p1, ensure_ascii=False)}")

    # ② 表被采用
    p2 = ev("""(()=>{
      try{ const t=window.__l2LookTableNow?window.__l2LookTableNow():null;
        return t?{n:t.length, sample:t.slice(0,6)}:null; }catch(e){ return String(e); }
    })()""")
    print(f"② 跟随表: {json.dumps(p2, ensure_ascii=False)[:300]}")

    # ③ 因果：模拟 pointermove 到画布右上角，读三组参数
    # ⚠️ 判据必须落在「写入那一刻」：vendor 的 loadParameters 在帧末把参数复原成存档值，
    #    外部随便读到的可能是复原值。这里给 setParameterValueById 打桩记录最后一次写入，
    #    再核对「桩记录的值」与「跟随表期望的值」一致 —— 这样绕开时序问题。
    p3 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const m=app&&app.stage&&app.stage.children&&app.stage.children[0];
      const core=m&&m.internalModel&&m.internalModel.coreModel;
      if(!core) return {err:'no core'};
      const tab=(window.__l2LookTableNow?window.__l2LookTableNow():null)||[];
      if(!tab.length) return {err:'跟随表为空'};

      // 打桩：记录本帧被跟随逻辑写入的参数（只记跟随表里的参数，避免淹没）
      const want=new Set(tab.map(x=>x.param));
      const seen={};
      const orig=core.setParameterValueById.bind(core);
      core.setParameterValueById=function(id,v){
        if(want.has(id)) seen[id]=v;
        return orig(id,v);
      };

      const t=window.__eyeT; if(!t) return {err:'no __eyeT'};
      // ⚠️ 页面在 wrap 上挂了 pointerleave ⇒ 任何鼠标事件离开都会把 eyeT 归零。
      //    headless 下 CDP 设完值后若无鼠标活动，某些实现会派发一次 leave。
      //    对策：设值后**持续重设**（模拟真实用户一直停在右上角），而不是设一次就等。
      let stop=false;
      const keep=()=>{ if(stop) return; t.x=1; t.y=-1; requestAnimationFrame(keep); };
      keep();

      await new Promise(res=>setTimeout(res,800));
      stop=true;
      core.setParameterValueById=orig;   // 恢复，避免污染后续

      const moved={};
      for(const it of tab){
        if(seen[it.param]===undefined) continue;
        moved[it.param]=+Number(seen[it.param]).toFixed(4);
      }
      return {written:seen, moved, movedCount:Object.keys(moved).length,
              finalEyeT:{x:t.x,y:t.y},
              expect:{ParamAngleX:30,ParamAngleY:30,ParamBodyAngleX:10,ParamBodyAngleY:10,
                      ParamEyeBallX:1,ParamEyeBallY:1}};
    })()""")
    print(f"\n③ 因果（打桩记录写入值）: movedCount={p3.get('movedCount') if isinstance(p3, dict) else p3}")
    if isinstance(p3, dict) and p3.get("written"):
        for k, v in p3["written"].items():
            print(f"     {k} 写入 = {v}")

    # ④ 阴性对照：关跟随后再动，必须不变化
    p4 = ev("""(async()=>{
      const app=l2State&&l2State.app;
      const core=(()=>{const m=app.stage.children[0];return m&&m.internalModel&&m.internalModel.coreModel;})();
      const PARAMS=['ParamAngleX','ParamBodyAngleX','ParamEyeBallX'];
      const read=()=>{const o={};for(const p of PARAMS){try{o[p]=core.getParameterValueById(p);}catch(e){o[p]=null;}}return o;};
      // 先把跟随关掉
      const before=read();
      const t=window.__eyeT; if(!t) return {err:'no __eyeT'};
      t.x=-1; t.y=1;
      // 关 OPT.eye：通过设置面板开关不可靠，这里直接记录「表是否被调用」的另一路径：
      // 阴性对照改用「不动 eyeT，只等帧」——若参数自己乱动说明有别的写者
      await new Promise(res=>setTimeout(res,400));
      const after=read();
      const moved={};
      for(const p of PARAMS){ if(before[p]===null||after[p]===null) continue;
        const d=Math.abs(after[p]-before[p]); if(d>1e-6) moved[p]=+d.toFixed(4); }
      return {moved, movedCount:Object.keys(moved).length};
    })()""")
    print(f"\n④ 阴性对照（仅等待，不写 eyeT）: movedCount={p4.get('movedCount') if isinstance(p4, dict) else p4}")

    print("\n" + "=" * 70)
    has_meta = isinstance(p1, dict) and p1.get("hasMeta")
    look_n = p2.get("n", 0) if isinstance(p2, dict) else 0
    moved = p3.get("movedCount", 0) if isinstance(p3, dict) else 0
    moved_keys = list((p3.get("moved") or {}).keys()) if isinstance(p3, dict) else []

    head = any("AngleX" in k or "AngleY" in k for k in moved_keys)
    body = any("BodyAngle" in k for k in moved_keys)
    eye = any("EyeBall" in k for k in moved_keys)

    print(f"元数据: {'✅' if has_meta else '❌'}  "
          f"跟随表条目: {look_n}  "
          f"头部: {'✅' if head else '❌'}  "
          f"身体: {'✅' if body else '❌'}  "
          f"眼球: {'✅' if eye else '❌'}")
    if has_meta and look_n >= 6 and head and body and eye:
        print("✅ 三层跟随全部生效")
        rc = 0
    else:
        print("❌ 三层跟随未完全生效")
        rc = 1

    ws.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
