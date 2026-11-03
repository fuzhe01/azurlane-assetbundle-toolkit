# -*- coding: utf-8 -*-
"""l2d_panel_cn_all.py — 验证面板四个分区都应用了中文名（只读，CDP）。

用户要求：「参数面板里的其它选项能应用中文的就应用中文
（换装参数和部件参数仍然是英文），我很好奇，互动区也有对应中文吗？」

四个分区的中文名来源各不相同：
  换装    → 它绑定的参数 ID → CubismDisplayInfoParameterName
  互动区  → 它绑定的参数 ID → 同上（互动区自身没有官方中文名）
  部件    → CubismDisplayInfoPartName
  参数    → CubismDisplayInfoParameterName

用法: py -3 scripts/diag/l2d_panel_cn_all.py --port 8777 --ship ougen_8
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
PORT = int(arg("--cdp", "9722"))
PROFILE = os.path.join(ROOT, ".diag", f"chrome_cnall_{PORT}")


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
    time.sleep(2)
    print(f"== 模型就绪 ({SHIP})\n")

    ev("""(async()=>{
      const b=document.getElementById('l2PanelBtn');
      if(b&&!b.classList.contains('on')) b.click();
      await new Promise(r=>setTimeout(r,1500));
      return true;
    })()""")

    r = ev("""(()=>{
      const pn=document.getElementById('l2panel');
      if(!pn) return {err:'无面板'};
      const out={};
      const hs=[...pn.querySelectorAll('h5')];
      for(const h of hs){
        const title=h.textContent.trim();
        const sec=title.split(' ')[0];
        const g=h.nextElementSibling;
        if(!g) continue;
        const rows=[...g.querySelectorAll('.prow')];
        let cn=0, en=0; const samples=[];
        for(const row of rows){
          const nm=row.querySelector('.nm');
          if(!nm) continue;
          const txt=nm.textContent.trim();
          // 英文判定：全 ASCII 且含 Param/Part/Touch 之类
          const isEn=/^[\\x00-\\x7F]+$/.test(txt) && /(Param|Part|Touch|^\\d)/i.test(txt);
          if(isEn) en++; else cn++;
          if(samples.length<4 && !isEn) samples.push({show:txt, title:nm.title});
        }
        out[sec]={rows:rows.length, withCn:cn, stillEn:en, samples:samples};
      }
      return out;
    })()""")
    print("=" * 80)
    print("四个分区的中文名应用情况")
    print("=" * 80)
    if not isinstance(r, dict) or r.get("err"):
        print("  !! 失败:", r)
        ws.close()
        return 1

    ok = True
    for sec in ("换装", "互动区", "部件", "参数"):
        d = r.get(sec)
        if not d:
            print(f"\n  {sec}: 未找到该分区")
            continue
        pct = (d["withCn"] / d["rows"] * 100) if d["rows"] else 0
        mark = "✅" if d["stillEn"] == 0 else ("⚠️" if pct > 50 else "❌")
        print(f"\n  {mark} {sec}: {d['withCn']}/{d['rows']} 有中文名（{pct:.0f}%），"
              f"仍英文 {d['stillEn']} 条")
        for s in d.get("samples") or []:
            print(f"       {s['show']}   (title={str(s['title'])[:60]})")
        if d["stillEn"] > 0:
            ok = False

    print("\n" + "=" * 80)
    print("✅ 四个分区全部应用中文名" if ok else "⚠️ 有分区仍有英文名（见上）")
    ws.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
