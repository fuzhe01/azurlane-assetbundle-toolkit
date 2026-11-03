# -*- coding: utf-8 -*-
"""l2d_silk_final_mechanism.py — 最终机制判定：参数正确但视觉不变，为什么（只读，CDP）。

机制层已全部验证通过（本仓库产物）：
  · 互动判定：点 Stock2 → 值变成 1 ✅（真实入口 __l2CostumeById）
  · 参数保留：动作期间 Stock2=1 保持 ✅（paramExec prio=40）
  · COSTUME_FOLLOW：Param500 跟随 Stock2 ✅（三层一致）
  · 像素差异：A(Stock2=0) vs B(Stock2=1) = **6.63%**（静置自检 0.0000%）

⇒ 参数链路完全正确，画面**确实有 6.63% 差异**。

本脚本回答最后一个问题：
  **这 6.63% 差异落在哪些件上？是不是丝袜应该变的那批？**

做法：冻结同一帧，只改 Stock2 / Param500，逐个 drawable 读 opacity，
列出「谁变了」，并把部件中文名打出来。
判据：若变化的是「丝袜件」→ 一切正常；若变化的是别的东西 → 找错了驱动。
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
URL = "http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8"
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11000
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkfm_{PORT}")


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % PROFILE)
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)

    chrome_tree.launch([
        BROWSER, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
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

    _id = [0]

    def ev(expr, timeout=400):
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
    for _ in range(120):
        if ev(READY) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 模型未就绪")
        ws.close()
        return 2
    time.sleep(3.0)
    print("== 模型就绪\n")

    # 部件中文名
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get("ougen_8") or {}).get("parts") or {}

    # 让参数处于「穿丝袜」态 → 播 drag1 → 冻结
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.2)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){} return true; })()")
    time.sleep(1.4)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    SNAP = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount();
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      let parent=null; try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      const o=[], parts=[];
      for(let i=0;i<nd;i++){ o.push(OP(i));
        parts.push((parent&&parent[i]>=0)?String(pids[parent[i]]||''):''); }
      return {ops:o, parts:parts};
    })()"""

    def setv(pairs):
        """停 ticker 下直接设值（模拟参数层完全生效）"""
        ev("""(()=>{ const a=l2State&&l2State.app;
          const c=a.stage.children[0].internalModel.coreModel;
          for(const [p,v] of %s){
            try{ c.setParameterValueById(p, v); }catch(e){}
            try{ const i=c.getParameterIndex(p);
                 if(i>=0&&c._savedParameters&&i<c._savedParameters.length) c._savedParameters[i]=v; }catch(e){}
          }
          try{ c.update(); }catch(e){}
          try{ a.renderer.render(a.stage); }catch(e){}
          return true; })()""" % json.dumps(pairs))
        time.sleep(0.25)
        return ev(SNAP)

    print("=" * 96)
    print("冻结 drag1 后，只改丝袜参数，逐件看 opacity")
    print("=" * 96)

    base = setv([["Stock1", 0], ["Stock2", 0], ["Param500", 0]])
    print(f"\n[A] 穿丝袜: Stock2=0 Param500=0")

    b1 = setv([["Stock1", 0], ["Stock2", 1], ["Param500", 1]])
    print(f"[B] 脱丝袜: Stock2=1 Param500=1")

    def cmp(a, b, label):
        oa, ob, parts = a.get("ops") or [], b.get("ops") or [], a.get("parts") or []
        diffs = []
        for i in range(min(len(oa), len(ob))):
            va, vb = oa[i], ob[i]
            if va is None or vb is None:
                continue
            if abs(va - vb) > 0.03:
                pn = parts[i] if i < len(parts) else ""
                diffs.append((i, pn, part_cn.get(pn, ""), va, vb))
        print(f"\n  {label}: 变化 {len(diffs)} 件")
        for i, pn, cn, va, vb in diffs[:30]:
            print(f"    d{i:<5} {pn:<10} {cn[:16]:<18} {va} → {vb}")
        return diffs

    d1 = cmp(base, b1, "Stock2+Param500 一起改（穿→脱）")

    # 再单独试：只改 Stock2（不动 Param500）
    c1 = setv([["Stock1", 0], ["Stock2", 1], ["Param500", 0]])
    d2 = cmp(base, c1, "只改 Stock2（Param500 保持 0）")

    # 单独试：只改 Param500
    c2 = setv([["Stock1", 0], ["Stock2", 0], ["Param500", 1]])
    d3 = cmp(base, c2, "只改 Param500（Stock2 保持 0）")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 96)
    print("判定")
    print("=" * 96)
    print(f"  Stock2+Param500 一起改 : {len(d1)} 件变化")
    print(f"  只改 Stock2            : {len(d2)} 件变化")
    print(f"  只改 Param500          : {len(d3)} 件变化")

    def silk_hits(arr):
        return [x for x in arr if any(k in (x[2] or "") for k in ("丝袜", "光腿", "裸足", "腿"))]

    for name, arr in (("一起改", d1), ("只 Stock2", d2), ("只 Param500", d3)):
        sh = silk_hits(arr)
        print(f"\n  [{name}] 其中丝袜/腿类: {len(sh)} 件")
        for i, pn, cn, va, vb in sh[:10]:
            print(f"      d{i} {pn} {cn}  {va}→{vb}")

    print("\n  ⇒ 若「丝袜/腿类」有变化，说明视觉确实随丝袜改变；")
    print("    用户看到的『一样』可能是**差异不明显**（大腿根/接缝处小面积）。")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())