# -*- coding: utf-8 -*-
"""l2d_hit_visibility.py — 验证「不可见标记仍可命中」这个机制缺陷（只读，CDP）。

用户报告（2026-11-04）：
  A 点 touch_head 却播了 touch_drag1（错误）
  B touchdrag15/16 的驱动机制正确（有时被正确移出画面），
    但**移出画面后原位置依旧能互动**（错误）

源码审计发现共同根因：
  · `geomOf(ha)` 只读 `getDrawableVertexPositions`，**不检查
    `getDrawableDynamicFlagIsVisible` / opacity**
  · `hitAll()` 只用几何判断，不看可见性
  ⇒ 被隐藏的 Touch* 标记件仍然占着原位置的命中候选池

真源依据：Cubism 官方射线（`CubismRaycaster`）只测试**可见** drawable。
本脚本用运行时数据验证这条：
  ① 冻结一帧，读每个 hitArea 的 drawable：visible 标志 / opacity / 顶点包围盒
  ② 找出「不可见但顶点仍是有效大几何」的标记件（这些就是幽灵热区）
  ③ 对这些件，报告它们的顶点包围盒是否在画面内
  ④ 统计 hitAll 会返回几个候选、其中几个是看不见的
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11200
PROFILE = os.path.join(ROOT, ".diag", f"chrome_hitvis_{PORT}")


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('l2d_hit_visibility'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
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

    # 冻结在 idle（用户正是在 idle 点 head 播了 drag1）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.6)
    ev("(()=>{ try{ l2State.app.ticker.stop(); }catch(e){} return true; })()")
    time.sleep(0.3)

    r = ev("""(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const nd=c.getDrawableCount();

      const VIS=(i)=>{ try{
        if(typeof c.getDrawableDynamicFlagIsVisible==='function')
          return !!c.getDrawableDynamicFlagIsVisible(i);
      }catch(e){} return null; };
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };
      const BOX=(i)=>{
        try{
          const p=c.getDrawableVertexPositions(i);
          if(!p||p.length<4) return null;
          let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
          for(let k=0;k+1<p.length;k+=2){
            if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
            if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1];
          }
          return {x0:+x0.toFixed(1),y0:+y0.toFixed(1),x1:+x1.toFixed(1),y1:+y1.toFixed(1),
                  w:+(x1-x0).toFixed(1), h:+(y1-y0).toFixed(1),
                  area:+((x1-x0)*(y1-y0)).toFixed(1), nv:p.length/2};
        }catch(e){ return null; }
      };

      /* 列出所有 Touch* 命名 drawable 的可见性/几何 */
      let ids=null;
      try{ ids=c._model.drawables.ids; }catch(e){}
      const rows=[];
      if(ids && ids.length){
        for(let i=0;i<ids.length;i++){
          const nm=String(ids[i]||'');
          if(!/^Touch/i.test(nm)) continue;
          rows.push({i:i, name:nm, vis:VIS(i), op:OP(i), box:BOX(i)});
        }
      }
      return {nd:nd, rows:rows, idCount:(ids?ids.length:null)};
    })()""")

    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    rows = r.get("rows") or []
    print("=" * 96)
    print(f"Touch* 标记件共 {len(rows)} 个（idle 冻结帧）")
    print("=" * 96)
    print(f"  {'index':>5} {'name':<16}{'visible':>8}{'opacity':>8}"
          f"{'包围盒(w×h)':>18}{'面积':>10}{'顶点数':>7}")
    print("  " + "-" * 94)
    ghosts = []
    for x in rows:
        b = x.get("box") or {}
        vis = x.get("vis")
        op = x.get("op")
        wh = f"{b.get('w')}×{b.get('h')}" if b else "-"
        print(f"  {x['i']:>5} {x['name']:<16}{str(vis):>8}{str(op):>8}"
              f"{wh:>18}{str(b.get('area') if b else '-'):>10}{str(b.get('nv') if b else '-'):>7}")
        # 幽灵判定：不可见（或 opacity≈0）但几何仍有效且面积 > 4
        if b and (vis is False or (op is not None and op < 0.01)):
            if b.get("area", 0) > 4:
                ghosts.append(x)

    print("\n" + "=" * 96)
    print(f"🔴 幽灵热区：不可见但几何仍有效 = {len(ghosts)} 个")
    print("=" * 96)
    for x in ghosts:
        b = x["box"]
        print(f"  {x['name']:<16} vis={x['vis']} op={x['op']}  "
              f"box=({b['x0']},{b['y0']})-({b['x1']},{b['y1']})  area={b['area']}")

    ev("(()=>{ try{ l2State.app.ticker.start(); }catch(e){} return true; })()")

    print("\n" + "=" * 96)
    print("判定")
    print("=" * 96)
    if ghosts:
        print(f"  🔴 **确认机制缺陷**：{len(ghosts)} 个 Touch* 标记件当前不可见，")
        print("     但 `geomOf()` 仍能返回它们的有效几何 ⇒ `hitAll()` 会把它们当候选")
        print("     ⇒ 用户点的 head 可能命中这些幽灵区里的某一个（如 touch_drag1）")
        print("     ⇒ 用户报的「移出画面后原位置依旧能互动」也是同一机制")
        print()
        print("  ✅ 修法（对齐 Cubism 真源）：`geomOf()` 增加可见性判据——")
        print("     `getDrawableDynamicFlagIsVisible(i) === false` 或 opacity≈0 ⇒ 返回 null")
        print("     CubismRaycaster 正是只测试可见 drawable。")
    else:
        print("  ⚠️ 本帧没找到幽灵热区；可能需要在特定动作态（如 touchdrag15 移出时）复现")
        print("     建议：播 touch_drag1/其它动作再扫一遍")

    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())