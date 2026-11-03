# -*- coding: utf-8 -*-
"""l2d_panel_probe.py — 验证参数面板的分区顺序与中文名（只读，CDP）。

判据：
  ① 分区顺序 = 换装 / 互动区 / 部件 / 参数
  ② 参数区里「显示文本」有官方中文名的比例（不是全 ParamXXX）
  ③ 内部 ID 仍保留在 title / dataset 里（过滤与探针要用）

用法: py -3 scripts/diag/l2d_panel_probe.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9555"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_panel_{PORT}")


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

    def ev(expr, timeout=90):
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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    # 打开参数面板（点按钮）
    opened = ev("""(async()=>{
      const b=document.getElementById('l2PanelBtn');
      if(!b) return {err:'无 l2PanelBtn'};
      if(!b.classList.contains('on')) b.click();
      await new Promise(r=>setTimeout(r,1200));
      const pn=document.getElementById('l2panel');
      return {on:!!(pn&&pn.classList.contains('on'))};
    })()""")
    print("面板打开:", json.dumps(opened, ensure_ascii=False))

    # ① 分区顺序
    p1 = ev("""(()=>{
      const pn=document.getElementById('l2panel');
      if(!pn) return {err:'无面板'};
      const hs=[...pn.querySelectorAll('h5')].map(h=>h.textContent.trim());
      return {sections:hs};
    })()""")
    print("\n① 分区顺序:", json.dumps(p1, ensure_ascii=False)[:400])

    # ② 参数区中文名比例
    p2 = ev("""(()=>{
      const pn=document.getElementById('l2panel');
      const hs=[...pn.querySelectorAll('h5')];
      const ph=hs.find(h=>h.textContent.startsWith('参数'));
      if(!ph) return {err:'找不到参数分区'};
      const g=ph.nextElementSibling;
      if(!g) return {err:'参数分区无容器'};
      const rows=[...g.querySelectorAll('.prow')];
      let cn=0, en=0; const samples=[];
      for(const r of rows){
        const nm=r.querySelector('.nm');
        if(!nm) continue;
        const txt=nm.textContent.trim();
        if(/^Param\d+$/i.test(txt)) en++;
        else { cn++; if(samples.length<8) samples.push({show:txt, title:nm.title}); }
      }
      return {rows:rows.length, withCn:cn, stillEn:en, samples:samples};
    })()""")
    print("\n② 参数区中文名:", json.dumps(p2, ensure_ascii=False)[:600])

    # ③ 内部 ID 是否保留
    p3 = ev("""(()=>{
      const pn=document.getElementById('l2panel');
      const rows=[...pn.querySelectorAll('.prow')];
      let withDataset=0;
      for(const r of rows){ if(r.dataset&&r.dataset.nm) withDataset++; }
      return {rows:rows.length, withDataset:withDataset};
    })()""")
    print("\n③ 内部 ID 保留:", json.dumps(p3, ensure_ascii=False))

    print("\n" + "=" * 70)
    print("判定")
    print("=" * 70)
    ok = True
    if isinstance(p1, dict) and p1.get("sections"):
        secs = p1["sections"]
        want = ["换装", "互动区", "部件", "参数"]
        got = [s.split()[0] for s in secs if s]
        got = [g for g in got if g in want]
        print(f"  顺序: {' → '.join(got)}")
        if got == want:
            print("  ✅ 顺序符合要求（换装/互动区/部件/参数）")
        else:
            print(f"  ❌ 期望 {want}")
            ok = False
    if isinstance(p2, dict):
        print(f"  中文名: {p2.get('withCn')}/{p2.get('rows')} 条，仍为 ParamXXX: {p2.get('stillEn')}")
        if p2.get("withCn", 0) > 0:
            print("  ✅ 参数面板已显示中文名")
        else:
            print("  ❌ 仍全是英文名")
            ok = False
        for s in (p2.get("samples") or [])[:5]:
            print(f"     {s['show']}  (title={s['title']})")
    if isinstance(p3, dict):
        if p3.get("withDataset") == p3.get("rows"):
            print("  ✅ 内部 ID 全部保留在 dataset（过滤可用）")
        else:
            print(f"  ⚠️ dataset 覆盖 {p3.get('withDataset')}/{p3.get('rows')}")

    print("\n" + ("✅ 面板验证通过" if ok else "❌ 面板有问题"))
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
