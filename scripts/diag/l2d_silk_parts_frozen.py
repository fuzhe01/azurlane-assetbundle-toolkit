# -*- coding: utf-8 -*-
"""l2d_silk_parts_frozen.py — 冻结帧后，看丝袜件到底怎么变（只读，CDP）。

上一版结论（可信，静置自检 0.000%）：
  idle       穿/脱差异 11.06%（对照 10.53%）
  touch_drag1       9.44%（对照 11.02%）
  touch_drag2       9.49%（对照 10.77%）
  touch_drag3       9.60%（对照 11.15%）
⇒ 三个动作与 idle 的表现几乎一致 ⇒ 丝袜**不是**固定播放

但需要看**具体哪些件变了**，以及为什么 idle 也有 11%。
（idle 有 11% 可能是正常换丝袜效果）

本脚本：冻结帧后，逐 drawable 列出 opacity 变化（不靠像素，直接读引擎值）。
这比像素更精确：能确定「哪个件变、变了多少」。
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
PORT = int(arg("--cdp", "10144"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkpf_{PORT}")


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

    # 部件中文名
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get(SHIP) or {}).get("parts") or {}

    SNAP_ALL = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount();
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      let parent=null;
      try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      const o=[], parts=[];
      for(let i=0;i<nd;i++){ o.push(OP(i));
        parts.push((parent&&parent[i]>=0)?String(pids[parent[i]]||''):''); }
      return {ops:o, parts:parts};
    })()"""

    def run(grp):
        ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
        time.sleep(2.2)
        ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
           % json.dumps(grp))
        time.sleep(1.4)
        ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
        time.sleep(0.25)

        def setv(s1, s2):
            ev("""(()=>{ const a=l2State&&l2State.app;
              const c=a.stage.children[0].internalModel.coreModel;
              for(const [p,v] of [['Stock1',%d],['Stock2',%d]]){
                try{ c.setParameterValueById(p,v); }catch(e){}
                try{ const i=c.getParameterIndex(p);
                     if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
              }
              try{ c.update(); }catch(e){}
              try{ a.renderer.render(a.stage); }catch(e){}
              return true; })()""" % (s1, s2))
            time.sleep(0.25)
            return ev(SNAP_ALL)

        # 四种组合（Stock1=屁股丝袜on, Stock2=全丝袜off）
        a = setv(0, 0)   # 穿全丝袜
        b = setv(0, 1)   # 全脱
        ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")
        return grp, a, b

    results = {}
    for grp in ("idle", "touch_drag1", "touch_drag2", "touch_drag3"):
        results[grp] = run(grp)

    print("=" * 92)
    print("冻结帧后：改 Stock2（0=穿全丝袜 → 1=脱），逐件 opacity 变化")
    print("=" * 92)

    for grp, a, b in results.values():
        if not isinstance(a, dict) or not isinstance(b, dict):
            print(f"\n【{grp}】数据缺失")
            continue
        oa, ob, parts = a.get("ops") or [], b.get("ops") or [], a.get("parts") or []
        diffs = []
        for i in range(min(len(oa), len(ob))):
            va, vb = oa[i], ob[i]
            if va is None or vb is None:
                continue
            if abs(va - vb) > 0.05:
                pn = parts[i] if i < len(parts) else ""
                diffs.append((i, pn, part_cn.get(pn, ""), va, vb))
        print(f"\n【{grp}】变化的件: {len(diffs)} 个")
        for i, pn, cn, va, vb in diffs[:20]:
            print(f"    d{i:<5} {pn:<10} {cn[:18]:<20} {va} → {vb}")
        if not diffs:
            print(f"    🔴 **零变化** ⇒ 该状态下丝袜切换完全不起作用")

    # 横向对比：三个动作的变化件集合是否一致
    print("\n" + "=" * 92)
    print("横向对比：三个动作的「变化件集合」与 idle 是否一致")
    print("=" * 92)
    sets = {}
    for grp, a, b in results.values():
        if not isinstance(a, dict) or not isinstance(b, dict):
            continue
        oa, ob = a.get("ops") or [], b.get("ops") or []
        ch = frozenset(i for i in range(min(len(oa), len(ob)))
                       if oa[i] is not None and ob[i] is not None and abs(oa[i] - ob[i]) > 0.05)
        sets[grp] = ch
        print(f"  {grp:<14} 变化 {len(ch)} 件: {sorted(ch)[:12]}")

    idle_set = sets.get("idle") or frozenset()
    for grp in ("touch_drag1", "touch_drag2", "touch_drag3"):
        s = sets.get(grp)
        if not s:
            continue
        same = (s == idle_set)
        print(f"\n  {grp} vs idle: {'✅ 完全相同' if same else '❌ 不同'}")
        if not same:
            print(f"     只在 {grp}: {sorted(s - idle_set)[:10]}")
            print(f"     只在 idle: {sorted(idle_set - s)[:10]}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    all_same = all((sets.get(g) or frozenset()) == idle_set
                   for g in ("touch_drag1", "touch_drag2", "touch_drag3"))
    if all_same and idle_set:
        print("  ✅ 三个动作的丝袜切换表现**与 idle 完全一致**")
        print("     ⇒ 丝袜切换在三个动作里**正常工作** ⇒ **T1 不成立**（不是固定播放）")
        print("     ⇒ 用户看到的「固定」可能是别的原因（如某个待机变体的构图）")
    elif not idle_set:
        print("  🔴 idle 下丝袜切换都无效 ⇒ **整体丝袜切换坏了**（不是三个动作的问题）")
    else:
        print("  ⚠️ 三个动作与 idle 表现不同，需逐项分析")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())