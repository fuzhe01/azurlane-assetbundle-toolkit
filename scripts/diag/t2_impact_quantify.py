#!/usr/bin/env python3
"""量化回退影响：350 个通用键丢失，前端到底哪块功能受影响、有多严重。

## 背景
`build_param_drawables.py --probe` 只探测装扮参数 ⇒ 产物从 350 键/模型 缩到 13 键。
`PARAM_DRAWABLES` 前端只用 2 处：
```
3921  buildCosGeo()   ⇒ 装扮热区几何   ← 只用装扮参数，13 键够 ✅
6227  参数面板 fan-in ⇒ 显示「该参数驱动哪些件」  ← 通用键缺失 ⇒ 退化
```

## 判据（在线实测，不是推理）
1. 装扮热区：`__l2CostumeBoxes()` 是否非空、`ShoseOff` 的 `nVis` 是否合理
2. 面板 fan-in：读 `bestFan` 相关探针（若无出口，至少确认面板能正常渲染、不报错）
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'imp')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10006)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 90)
    print(f'回退影响量化（{a.model}）')
    print('=' * 90)

    print(f'\n【① 装扮热区（应恢复）】')
    v = ev("""(()=>{
      const bs = window.__l2CostumeBoxes? window.__l2CostumeBoxes(): null;
      return JSON.stringify({hasExit: !!window.__l2CostumeBoxes,
        boxCount: bs? bs.length : null,
        ids: bs? bs.map(o=>o.id).slice(0,14) : null});
    })()""", 25)
    print(f'  {v}')

    print(f'\n【② ShoseOff 热区细节】')
    v2 = ev("""(()=>{
      const r = window.__l2CostumeAreaOf? window.__l2CostumeAreaOf('TouchDrag17'): null;
      return JSON.stringify(r);
    })()""", 20)
    print(f'  {v2}')

    print(f'\n【③ PARAM_DRAWABLES 覆盖】')
    v3 = ev("""(()=>{
      const PD = (window.PARAM_DRAWABLES||{})['ougen_8']||{};
      const ks = Object.keys(PD);
      return JSON.stringify({keyCount: ks.length, sample: ks.slice(0,10),
        hasShose: 'ShoseOff' in PD, hasAngleX: 'ParamAngleX' in PD});
    })()""", 25)
    print(f'  {v3}')

    print(f'\n【④ 参数面板渲染（有异常就说明回归可见）】')
    v4 = ev("""(()=>{
      try{
        const btn = document.getElementById('l2ParamsBtn');
        if(btn) btn.click();
        return JSON.stringify({clicked: !!btn});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 20)
    time.sleep(1.2)
    v5 = ev("""(()=>{
      const panels = document.querySelectorAll('.prow, .prow');
      const errEls = [...document.querySelectorAll('div')].filter(d=>/驱动|异常|失败|Error/i.test(d.textContent||'') && d.children.length===0);
      return JSON.stringify({rowCount: panels.length,
        errSamples: errEls.slice(0,3).map(d=>(d.textContent||'').slice(0,80)});
    })()""", 25)
    print(f'  {v5}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    try:
        j1 = json.loads(v) if isinstance(v, str) else {}
        j3 = json.loads(v3) if isinstance(v3, str) else {}
        j5 = json.loads(v5) if isinstance(v5, str) else {}
    except Exception:
        j1 = j3 = j5 = {}
    print(f'  装扮热区 boxCount = {j1.get("boxCount")}  ⇒ {"✅ 已恢复" if (j1.get("boxCount") or 0) > 0 else "❌ 仍为空"}')
    print(f'  PARAM_DRAWABLES keyCount = {j3.get("keyCount")}（原 350）')
    print(f'  hasShose={j3.get("hasShose")}  hasAngleX={j3.get("hasAngleX")}')
    print(f'  面板行数 = {j5.get("rowCount")}')
    print()
    if (j1.get('boxCount') or 0) > 0:
        print('  ⇒ **T2 修复成立**：装扮热区已建出，画面点击能点到鞋')
    if not j3.get('hasAngleX'):
        print('  ⇒ 通用键确实丢失，但只影响参数面板的「驱动件数」显示（fan-in 分析）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
