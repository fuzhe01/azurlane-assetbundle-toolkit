# -*- coding: utf-8 -*-
"""l2d_silk_relocate.py — 用**部件名反查**重新定位丝袜 drawable（只读，CDP）。

为什么重做：上一轮我直接用硬编码编号 562/569/733 扫描，结果「三态 opacity 恒为 0、
零参数能驱动」——**说明编号对不上当前产物**，或那些件本就不参与渲染。

正确做法（真源清单 D-0 的结论）：
  `core._partIds[parentPartIndices[i]]` 才是 drawable 的真实部件名。
先按**部件中文名**（丝袜大腿/全光腿/全丝袜/无丝袜）找到 part 索引，
再收集这些 part 名下**全部** drawable，然后：
  ① 列出它们的 opacity 初始值（区分「本来就隐藏」与「被参数控制」）
  ② 对每个候选参数扫一遍，看谁能改变它们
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

# 按中文名匹配丝袜相关部件
KEYWORDS = ["丝袜大腿", "全光腿", "全丝袜", "无丝袜", "脱丝袜", "丝袜彩蛋",
            "新的腿", "左腿", "右腿", "小腿", "裸足"]


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


SRV = arg("--port", "8777")
SHIP = arg("--ship", "ougen_8")
PORT = int(arg("--cdp", "10078"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_silkrel_{PORT}")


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
    time.sleep(3.0)
    print(f"== 模型就绪 ({SHIP})\n")

    # Python 侧读部件中文名
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get(SHIP) or {}).get("parts") or {}

    r = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount();
      let parent=null;
      try{ parent=c._model.drawables.parentPartIndices; }catch(e){}
      const pids=c._partIds||[];
      if(!parent) return {err:'拿不到 parentPartIndices'};

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };

      /* 列出「部件名 → drawable 索引」全映射 */
      const byPart={};
      for(let i=0;i<nd;i++){
        const p=parent[i];
        if(p<0) continue;
        const nm=String(pids[p]||('P'+p));
        (byPart[nm]=byPart[nm]||[]).push(i);
      }
      return {nd:nd, byPart:byPart,
              ops: (()=>{ const o={}; for(let i=0;i<nd;i++){ o[i]=OP(i); } return o; })(),
              partIds: pids.slice(0)};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print(f"  总 drawable {r.get('nd')} 个\n")

    # 找丝袜相关部件
    print("=" * 92)
    print("按部件中文名找丝袜/腿部相关部件（含其名下 drawable）")
    print("=" * 92)
    targets = []
    by_part = r.get("byPart") or {}
    ops = r.get("ops") or {}
    for pname, drawables in sorted(by_part.items()):
        cn = part_cn.get(pname, "")
        if not cn:
            continue
        if not any(k in cn for k in KEYWORDS):
            continue
        vis = [ops.get(str(d)) for d in drawables]
        nz = sum(1 for v in vis if v is not None and v > 0.01)
        print(f"  {pname:<10} {cn:<20} drawable {drawables}  可见 {nz}/{len(drawables)}")
        targets.append({"part": pname, "cn": cn, "drawables": drawables})

    print(f"\n  命中 {len(targets)} 个部件")

    # 只挑「初始可见」的（那些看不见的可能是别的状态专用件）
    all_targets = []
    for t in targets:
        for d in t["drawables"]:
            all_targets.append(d)
    print(f"\n  待考察的 drawable 总数: {len(all_targets)}")

    # 关键：对每个参数扫一遍，看能否改变这些件的 opacity
    print("\n" + "=" * 92)
    print("扫描：哪个参数能改变这些丝袜/腿件的可见性")
    print("=" * 92)

    rr = ev("""(async()=>{
      const w=ms=>new Promise(r=>setTimeout(r,ms));
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const N=c.getParameterCount();
      const ids=c._parameterIds||[];
      const T=__TARGETS__;

      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const opT=()=>T.map(i=>OP(i));

      /* 先回 idle 作基线 */
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3200);
      const baseVals=[]; for(let i=0;i<N;i++) baseVals.push(c.getParameterValueByIndex(i));
      const restore=()=>{ for(let i=0;i<N;i++) c.setParameterValueByIndex(i, baseVals[i]);
                          c.update(); };
      restore();
      const baseOps=opT();

      const hits=[];
      for(let p=0;p<N;p++){
        const lo=c.getParameterMinimumValue(p), hi=c.getParameterMaximumValue(p);
        const cur=baseVals[p];
        const target=(Math.abs(cur-lo)>Math.abs(cur-hi))?lo:hi;
        if(Math.abs(target-cur)<1e-6) continue;
        restore();
        c.setParameterValueByIndex(p, target);
        c.update();
        const ops=opT();
        let changed=0; const detail=[];
        for(let k=0;k<T.length;k++){
          const b=baseOps[k], o=ops[k];
          if(b===null||o===null) continue;
          if(Math.abs(b-o)>0.01){ changed++;
            detail.push({d:T[k], from:b, to:o}); }
        }
        if(changed>0) hits.push({pid:String(ids[p]), idx:p, target:+target.toFixed(2),
                                 changed:changed, detail:detail.slice(0,6)});
      }
      restore();
      return {N:N, T:T, baseOps:baseOps, hitCount:hits.length, hits:hits.slice(0,25)};
    })()""".replace("__TARGETS__", json.dumps(all_targets)))

    if not isinstance(rr, dict) or rr.get("err"):
        print("  !! 扫描失败:", rr)
        ws.close()
        return 1

    print(f"  基线（idle）这些件的 opacity: {rr.get('baseOps')}")
    print(f"  命中 **{rr.get('hitCount')}** 个参数能改变它们\n")
    for h in (rr.get("hits") or []):
        print(f"  {h['pid']:<20}(idx={h['idx']:<4}) → {h['target']:<6} "
              f"改变 {h['changed']} 件")
        for d in (h.get("detail") or []):
            print(f"      drawable {d['d']:<5} {d['from']} → {d['to']}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())