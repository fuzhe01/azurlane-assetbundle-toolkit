# -*- coding: utf-8 -*-
"""c4_renderer_enabled_probe.py — 测 C4 的正确判据（渲染器 enabled 等价物）（只读，CDP）。

## 背景（官方 SDK 源码确认）

```csharp
// CubismRaycaster.Raycast 里唯一的跳过判据
if (!raycastable.MeshRenderer.enabled) { continue; }
```

## 我们的困境

| 判据 | 实测 | 后果 |
|---|---|---|
| `getDrawableDynamicFlagIsVisible` | `Touch*` 静止态 false | 照搬 ⇒ 全部判定区失效（已证伪） |
| opacity | 标记件 = 0 | 同上 |
| 顶点退化（0.5×0.5） | 静止标记件与被移出件**都是** 0.5×0.5 | 区分不了 |

⇒ 只剩「渲染器 enabled」这条路，需实测它在我们的 web 运行时里对应什么。

## 我们要找的

在 pixi-live2d-display + Cubism4 web 运行时里，官方 `MeshRenderer.enabled`
的等价物最可能是 Cubism Core 的 `dynamicFlags` 位掩码里的 **IS_VISIBLE 位**
或渲染器层面的 `_renderOrder` / mask 状态。

**但 `getDrawableDynamicFlagIsVisible` 就是读那个位**，已证伪。

⇒ 所以要换个思路：**实测「静止标记件」和「被动作移出的标记件」在
所有可读属性上的差异**，找出唯一区分它们的那个属性。

## 测法

选取 `ougen_8` 的 `TouchDrag15`（用户明确说会被正确移出画面）：
  A 静止态（idle）
  B 播 `touch_drag1`（该动作会把部分 TouchDrag 移出）
对每个可读属性，比较 A/B 是否有差异。
差异的属性 ⇒ 候选判据。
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
import paths as P  # noqa: E402

MODEL = "ougen_8"
PORT = 13300
PROFILE = os.path.join(P.ROOT, ".diag", "c4probe", "s")
URL = f"http://127.0.0.1:8777/gallery_v2/index.html?ship={MODEL}"

# 枚举所有能读到的 per-drawable 属性
PROBE = """(()=>{
  const a=l2State&&l2State.app;
  const im=a.stage.children[0].internalModel;
  const c=im.coreModel;
  const r=im.renderer;
  const nd=c.getDrawableCount();
  let ids=null; try{ ids=c._model.drawables.ids; }catch(e){}

  const rows=[];
  const TARGETS=[];
  for(let i=0;i<(ids?ids.length:0);i++){
    const nm=String(ids[i]||'');
    if(/^Touch/i.test(nm)) TARGETS.push(i);
  }

  const readOne=(i)=>{
    const o={i:i, name:ids?String(ids[i]||''):('#'+i)};
    /* 1 Cubism 动态可见标志 */
    try{ o.dynVisible = (typeof c.getDrawableDynamicFlagIsVisible==='function')
      ? !!c.getDrawableDynamicFlagIsVisible(i) : null; }catch(e){ o.dynVisible='err'; }
    /* 2 opacity */
    try{ o.opacity = +Number(c.getDrawableOpacity(i)).toFixed(3); }catch(e){ o.opacity='err'; }
    /* 3 顶点包围盒 */
    try{
      const v=c.getDrawableVertexPositions(i);
      if(v&&v.length>=4){
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<v.length;k+=2){
          if(v[k]<x0)x0=v[k]; if(v[k]>x1)x1=v[k];
          if(v[k+1]<y0)y0=v[k+1]; if(v[k+1]>y1)y1=v[k+1];
        }
        o.bbox=[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)];
        o.area=+((x1-x0)*(y1-y0)).toFixed(2);
      } else { o.bbox=null; o.area=null; }
    }catch(e){ o.bbox='err'; }
    /* 4 渲染器层：是否有 renderOrder / enabled 之类 */
    try{
      const dr=(r._drawables||[])[i] || (r.drawables||[])[i] || null;
      if(dr){
        o.rKeys = Object.keys(dr).slice(0,10);
        o.rEnabled = (dr.enabled!==undefined)?dr.enabled:null;
        o.rVisible = (dr.visible!==undefined)?dr.visible:null;
        o.rAlpha = (dr.alpha!==undefined)?+Number(dr.alpha).toFixed(3):null;
      } else { o.rKeys='无'; }
    }catch(e){ o.rKeys='err'; }
    /* 5 是否是 mask / maskee */
    try{
      o.isMask = (typeof c.getDrawableDynamicFlagIsVisible==='function')
        ? ((c._model.drawables.dynamicFlags[i] & 4) ? true : false) : null;
    }catch(e){ o.isMask='err'; }
    /* 6 原始 dynamicFlags 位 */
    try{ o.dynFlags = c._model.drawables.dynamicFlags[i]; }catch(e){ o.dynFlags='err'; }
    return o;
  };

  return {nd:nd, targets:TARGETS, rows:TARGETS.map(readOne),
          hasRendererDrawables: !!(r&&(r._drawables||r.drawables))};
})()"""


def main():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
          % PROFILE.replace("\\", "\\\\"))
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.5)
    chrome_tree.launch([
        P.CHROME, f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
        f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check",
        "--headless=new", "--window-size=1400,950", URL],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(120):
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

    st = [0]

    def ev(expr, tmo=200):
        st[0] += 1
        ws.send(json.dumps({"id": st[0], "method": "Runtime.evaluate",
                            "params": {"expression": expr, "awaitPromise": True,
                                       "returnByValue": True, "timeout": tmo * 1000}}))
        end = time.time() + tmo
        while time.time() < end:
            try:
                m = json.loads(ws.recv())
            except Exception:
                return {"err": "recv"}
            if m.get("id") == st[0]:
                r = m.get("result", {})
                if "exceptionDetails" in r:
                    return {"err": json.dumps(r["exceptionDetails"], ensure_ascii=False)[:200]}
                return r.get("result", {}).get("value")
        return {"err": "timeout"}

    ready = ("(()=>{try{const a=(typeof l2State!=='undefined'&&l2State)?l2State.app:null;"
             "const m=a&&a.stage&&a.stage.children&&a.stage.children[0];"
             "return !!(m&&m.internalModel);}catch(e){return false}})()")
    for _ in range(120):
        if ev(ready) is True:
            break
        time.sleep(0.5)
    else:
        print("!! 未就绪")
        ws.close()
        return 2
    time.sleep(2.5)

    # A: 静止态
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.5)
    A = ev(PROBE)
    print("=" * 96)
    print("A 静止态（idle）")
    print("=" * 96)
    print(f"  drawable 总数 {A.get('nd')}  Touch* 目标 {len(A.get('targets') or [])} 个")
    print(f"  渲染器 drawables 可读: {A.get('hasRendererDrawables')}")

    # B: 播 drag1
    ev("(()=>{ try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){} return true; })()")
    time.sleep(1.5)
    B = ev(PROBE)

    # 比对
    def key_of(r):
        return r.get("name")

    arows = {key_of(r): r for r in (A.get("rows") or [])}
    brows = {key_of(r): r for r in (B.get("rows") or [])}

    print("\n" + "=" * 96)
    print("静止态 vs 动作态：哪个属性有差异（⇒ 候选判据）")
    print("=" * 96)
    FIELDS = ["dynVisible", "opacity", "area", "rEnabled", "rVisible", "rAlpha",
              "isMask", "dynFlags"]
    print(f"  {'区名':<16}" + "".join(f"{f:>13}" for f in FIELDS))
    print("  " + "-" * (16 + 13 * len(FIELDS)))
    diff_counts = {f: 0 for f in FIELDS}
    for name in sorted(arows):
        if name not in brows:
            continue
        a, b = arows[name], brows[name]
        cells = []
        for f in FIELDS:
            va, vb = a.get(f), b.get(f)
            if va != vb:
                diff_counts[f] += 1
                cells.append(f"*{str(va)}→{str(vb)[:8]}")
            else:
                cells.append(str(va)[:12])
        print(f"  {name:<16}" + "".join(f"{c:>13}" for c in cells))

    print("\n" + "=" * 96)
    print("属性差异统计（哪些属性真的能区分两态）")
    print("=" * 96)
    for f in FIELDS:
        n = diff_counts[f]
        mark = "✅ 可区分" if n > 0 else "❌ 两态相同"
        print(f"  {f:<16}差异 {n:>3} 个  {mark}")

    print("\n" + "=" * 96)
    print("判定")
    print("=" * 96)
    usable = [f for f in FIELDS if diff_counts[f] > 0]
    if usable:
        print(f"  ✅ 可区分的属性: {usable}")
        print(f"  ⇒ 这些可作为 C4 判据的候选")
        for f in usable:
            print(f"     {f}: 差异 {diff_counts[f]} 个区")
    else:
        print("  🔴 **所有属性在两态下都相同** ⇒ 无法用属性区分")
        print("     ⇒ C4 必须从别处找判据（如渲染器内部状态）")

    # 打印渲染器结构帮助定位
    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const r=a.stage.children[0].internalModel.renderer;
      if(!r) return {err:'no renderer'};
      const out={keys:Object.keys(r).slice(0,25)};
      try{
        const dr=r._drawables||r.drawables;
        if(dr&&dr.length) out.firstDrawableKeys=Object.keys(dr[0]).slice(0,15);
      }catch(e){}
      return out;
    })()""")
    print(f"\n  渲染器结构: {json.dumps(r, ensure_ascii=False)[:300]}")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())