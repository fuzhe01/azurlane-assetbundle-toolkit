# -*- coding: utf-8 -*-
"""l2d_t3_find_butt_parts.py — 找「臀部特写」到底对应哪些 drawable/部件（只读，CDP）。

上一版（l2d_param91_97_matrix.py）的假设是错的：
  `Param91` = 「常规提示点位off」、`Param97` = 「l2d+点触提示」
  → 它们是**互动按钮提示**，不是臀部特写开关。

`idle9` 的中文语境是「臀部特写」，要找的是**它让哪些部件变大/位移**。
可能机制：
  H1 某个**部件**（Part）在 idle9 里 opacity 变化
  H2 某组**参数**把整幅画面推近（相机参数）
  H3 某些 drawable 的**顶点**位移（放大）

本脚本：对比 idle 与 idle9 冻结态下，
  ① 所有 842 个 drawable 的 **opacity 差**
  ② 所有 842 个 drawable 的 **顶点位移**
  ③ 若差异集中在少数部件，输出它们的中文名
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
PORT = int(arg("--cdp", "9933"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_t3butt_{PORT}")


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
      const nd=c.getDrawableCount();

      const partName=(i)=>{ try{
        const p=c._model.drawables.parentPartIndices[i];
        return (p>=0 && c._partIds[p]) ? c._partIds[p] : ('?'+p);
      }catch(e){ return '?'; } };
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const VP=(i)=>{ try{ const v=c.getDrawableVertexPositions(i);
        if(!v||!v.length) return null;
        // 包围盒 + 顶点数
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<v.length;k+=2){ if(v[k]<x0)x0=v[k]; if(v[k]>x1)x1=v[k];
          if(v[k+1]<y0)y0=v[k+1]; if(v[k+1]>y1)y1=v[k+1]; }
        return {box:[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)],
                cx:+((x0+x1)/2).toFixed(2), cy:+((y0+y1)/2).toFixed(2),
                w:+(x1-x0).toFixed(2), h:+(y1-y0).toFixed(2)};
      }catch(e){ return null; } };

      const snapAll=()=>{
        const o=[], v=[];
        for(let i=0;i<nd;i++){ o.push(OP(i)); v.push(VP(i)); }
        return {op:o, vp:v};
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

      // idle
      try{ window.__l2play&&window.__l2play('idle'); }catch(e){}
      await w(3500);
      await freeze();
      const A=snapAll();
      // idle9
      try{ window.__l2play&&window.__l2play('idle9'); }catch(e){}
      await w(3500);
      await freeze();
      const B=snapAll();

      // 差异
      const opDiff=[], vpDiff=[];
      for(let i=0;i<nd;i++){
        if(A.op[i]!==null&&B.op[i]!==null&&Math.abs(A.op[i]-B.op[i])>0.01)
          opDiff.push({i:i, part:partName(i), from:+A.op[i].toFixed(2), to:+B.op[i].toFixed(2)});
        if(A.vp[i]&&B.vp[i]){
          const d=Math.abs(A.vp[i].cx-B.vp[i].cx)+Math.abs(A.vp[i].cy-B.vp[i].cy)
                 +Math.abs(A.vp[i].w-B.vp[i].w)+Math.abs(A.vp[i].h-B.vp[i].h);
          if(d>1) vpDiff.push({i:i, part:partName(i), d:+d.toFixed(1),
                               aBox:A.vp[i].box, bBox:B.vp[i].box,
                               aWH:[A.vp[i].w,A.vp[i].h], bWH:[B.vp[i].w,B.vp[i].h]});
        }
      }
      // 按部件聚合
      const byPart={};
      for(const x of opDiff){ (byPart[x.part]=byPart[x.part]||{op:[],vp:[],n:0}); byPart[x.part].op.push(x); byPart[x.part].n++; }
      for(const x of vpDiff){ (byPart[x.part]=byPart[x.part]||{op:[],vp:[],n:0}); byPart[x.part].vp.push(x); byPart[x.part].n++; }

      return {nd:nd, opDiffCount:opDiff.length, vpDiffCount:vpDiff.length,
              opDiff:opDiff.slice(0,40), vpDiff:vpDiff.slice(0,25),
              byPart:byPart};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    print("=" * 92)
    print(f"idle vs idle9：{r.get('nd')} 个 drawable 中")
    print(f"  opacity 变化 {r.get('opDiffCount')} 件 / 顶点位移 {r.get('vpDiffCount')} 件")
    print("=" * 92)

    print("\n【opacity 变化】")
    for x in (r.get("opDiff") or [])[:25]:
        print(f"  drawable {x['i']:<5} 部件={x['part']:<10} {x['from']} → {x['to']}")

    print("\n【顶点位移最大的】")
    for x in sorted(r.get("vpDiff") or [], key=lambda y: -y["d"])[:20]:
        print(f"  drawable {x['i']:<5} 部件={x['part']:<10} 位移={x['d']:<8} "
              f"尺寸 {x['aWH']} → {x['bWH']}")

    # 部件聚合
    print("\n" + "=" * 92)
    print("按部件聚合（影响面最大的）")
    print("=" * 92)
    bp = r.get("byPart") or {}
    items = sorted(bp.items(), key=lambda kv: -(len(kv[1]["vp"]) + len(kv[1]["op"])))

    # 载入部件中文名（在 Python 侧）
    meta_p = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
    part_cn = {}
    if os.path.isfile(meta_p):
        with open(meta_p, encoding="utf-8") as f:
            md = json.load(f)
        part_cn = (md.get(SHIP) or {}).get("parts") or {}

    for pname, d in items[:15]:
        cn = part_cn.get(pname, "(无中文名)")
        print(f"\n  {pname:<10} {cn:<22} opacity {len(d['op'])} 件 / 顶点 {len(d['vp'])} 件")
        for x in d["vp"][:4]:
            print(f"      drawable {x['i']:<5} 位移 {x['d']:<8} 尺寸 {x['aWH']} → {x['bWH']}")
        for x in d["op"][:3]:
            print(f"      drawable {x['i']:<5} op {x['from']} → {x['to']}")

    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    print(f"  「idle9 臀部特写」在数据上的表现：")
    print(f"    · opacity 变化 {r.get('opDiffCount')} 件")
    print(f"    · 顶点位移 {r.get('vpDiffCount')} 件")
    if (r.get("vpDiffCount") or 0) > 500:
        print(f"  ⇒ **超过一半 drawable 的顶点都动了** ⇒ 这是「整幅画面放大/推近」")
        print(f"     （相机/画布级变化，而不是某几个部件显隐）")
        print(f"     ⇒ 要找的是**画布/相机参数**，不是部件开关")
    else:
        print(f"  ⇒ 变化集中在少数部件 ⇒ 是部件级差异，可按部件名定位")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())