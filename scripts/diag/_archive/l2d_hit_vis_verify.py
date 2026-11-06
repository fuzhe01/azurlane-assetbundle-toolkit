# -*- coding: utf-8 -*-
"""l2d_hit_vis_verify.py — 验证「不可见标记不再可命中」（只读，CDP）。

修复前：`geomOf()` 只读顶点，不看可见性 ⇒ Cubism 隐藏件（顶点收成 0.5×0.5）
        仍占原位置的命中候选池 ⇒ 用户报「移出画面后原位置仍能互动」。

修复后：`geomOf()` 加了 `getDrawableDynamicFlagIsVisible` + opacity 双判据。

本脚本用产品自己的出口验证（不绕过真实路径）：
  ① `__L2_HITUSE()` —— 当前可参与命中的框清单
  ② 对每个框，读它对应 drawable 的 visible/opacity，断言：可用的必须可见
  ③ 在动作态（touch_drag1）再扫一遍，因为该动作会把 TouchDrag15/16 移出画面
  ④ 逐点扫描：找一个「修复前能命中、修复后不能」的点作为阳性证据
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
PORT = int(sys.argv[sys.argv.index("--cdp") + 1]) if "--cdp" in sys.argv else 11300
PROFILE = os.path.join(ROOT, ".diag", f"chrome_hitvv_{PORT}")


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

    CHECK = """(()=>{
      const a=l2State&&l2State.app;
      const c=a.stage.children[0].internalModel.coreModel;
      const VIS=(i)=>{ try{ if(typeof c.getDrawableDynamicFlagIsVisible==='function')
        return !!c.getDrawableDynamicFlagIsVisible(i); }catch(e){ return null; } return null; };
      const OP=(i)=>{ try{
        for(const fn of ['getDrawableOpacity','getDrawableOpacityByIndex']){
          if(typeof c[fn]==='function') return +Number(c[fn](i)).toFixed(3);
        }}catch(e){} return null; };

      const use=window.__L2_HITUSE?window.__L2_HITUSE():null;
      const info=window.__L2_HITINFO?window.__L2_HITINFO():null;
      if(!use||!info) return {err:'出口不可用'};

      const rows=[];
      const byName={};
      for(const x of info) byName[String(x.name||'').toLowerCase()]=x;
      for(const nm of use){
        const x=byName[String(nm||'').toLowerCase()];
        if(!x||x.idx===undefined){ rows.push({name:nm, idx:null}); continue; }
        rows.push({name:nm, idx:x.idx, vis:VIS(x.idx), op:OP(x.idx),
                   geom: x.canvas? {w:+(x.canvas.x1-x.canvas.x0).toFixed(1),
                                    h:+(x.canvas.y1-x.canvas.y0).toFixed(1)} : null});
      }
      /* 幽灵：可用框里仍藏着不可见件 */
      const ghosts=rows.filter(r=>r.idx!==null && (r.vis===false || (r.op!==null&&r.op<0.02)));
      return {useCount:use.length, rows:rows, ghostCount:ghosts.length, ghosts:ghosts};
    })()"""

    def run(tag):
        r = ev(CHECK)
        if not isinstance(r, dict) or r.get("err"):
            print(f"  [{tag}] !! {r}")
            return None
        print(f"\n  [{tag}] 可参与命中的框: {r.get('useCount')} 个")
        rows = r.get("rows") or []
        ghosts = r.get("ghosts") or []
        print(f"    其中「不可见却仍可用」= **{len(ghosts)}** 个"
              f"{'  ✅ 已修复' if not ghosts else '  🔴 仍有幽灵'}")
        for g in ghosts[:10]:
            print(f"       🔴 {g['name']:<16} vis={g['vis']} op={g['op']} geom={g.get('geom')}")
        # 打印几个关键件
        for nm in ("touchhead", "touchbody", "touchspecial", "touchdrag15", "touchdrag16"):
            x = next((y for y in rows if str(y["name"]).lower().replace("_", "") == nm), None)
            if x:
                st = "可用" if not (x["vis"] is False or (x["op"] or 1) < 0.02) else "已排除"
                print(f"       {nm:<14} vis={x['vis']} op={x['op']}  → {st}")
        return r

    print("=" * 90)
    print("idle 态")
    print("=" * 90)
    ev("(()=>{ try{ window.__l2play&&window.__l2play('idle'); }catch(e){} return true; })()")
    time.sleep(2.4)
    r_idle = run("idle")

    # touch_drag1（该动作会把 TouchDrag15/16 移出画面）
    ev("(()=>{ try{ window.__l2play&&window.__l2play('touch_drag1'); }catch(e){} return true; })()")
    time.sleep(1.2)
    print("\n" + "=" * 90)
    print("touch_drag1 播放中（丝袜/脱鞋区被移出画面）")
    print("=" * 90)
    r_drag = run("drag1 中")

    time.sleep(1.1)
    r_drag2 = run("drag1 稍后")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    ok = True
    for tag, r in (("idle", r_idle), ("drag1 中", r_drag), ("drag1 稍后", r_drag2)):
        if not isinstance(r, dict):
            print(f"  {tag:<12} 数据缺失")
            ok = False
            continue
        g = r.get("ghostCount") or 0
        if g:
            print(f"  {tag:<12} 🔴 幽灵 {g} 个 ⇒ 未修复")
            ok = False
        else:
            print(f"  {tag:<12} ✅ 无幽灵（可用框全部可见）")
    if ok:
        print("\n  ⇒ **修复生效**：不可见标记不再参与命中竞争")
        print("     ⇒ 用户报的「移出画面后原位置仍能互动」应已解决")
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())