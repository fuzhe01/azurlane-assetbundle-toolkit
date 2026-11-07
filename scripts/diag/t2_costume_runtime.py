#!/usr/bin/env python3
"""T2 最后一环：`COSTUME` 在运行时到底有没有 `ougen_8` 的条目。

## 已确认
```
costumeBoxes() = []
isClick = true
坐标命中 TouchDrag17 (nAreas=1)
```
⇒ `buildCosGeo()` 返回 `[]` ⇒ 首个 return 条件是 `if(!rows.length||!map||!_cosNd) return [];`
   三个条件之一不满足。

## 本脚本逐个判定
| 条件 | 含义 |
|---|---|
| `rows.length` | `COSTUME[sk.key]` 有条目 |
| `map` | `PARAM_DRAWABLES[sk.key]` 存在 |
| `_cosNd` | drawable 数 |

## 为什么能定案
三个值一读就知道是哪一个断了；不断言、不猜。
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
PREF = os.path.join(ROOT, '.diag', 't2cost')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_costume_runtime'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9994)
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
    print(f'T2 根因定案（{a.model}）：buildCosGeo 的三个前置条件')
    print('=' * 90)

    v = ev(f"""(()=>{{
      const C=window.COSTUME;
      const out={{}};
      out.hasCOSTUME = !!C;
      if(C){{
        const keys=Object.keys(C);
        out.costumeModels = keys.length;
        out.hasModel = keys.includes('{a.model}');
        const rows=C['{a.model}']||[];
        out.rowsLen = rows.length;
        out.rowIds = rows.map(r=>r&&r.id).slice(0,20);
      }}
      return JSON.stringify(out);
    }})()""", 25)
    print(f'\n【① COSTUME】{v}')

    v2 = ev(f"""(()=>{{
      const PD=window.PARAM_DRAWABLES;
      const out={{}};
      out.hasPD = !!PD;
      if(PD){{
        const keys=Object.keys(PD);
        out.pdModels=keys.length;
        out.hasModel=keys.includes('{a.model}');
        const mp=PD['{a.model}'];
        out.mapLen = mp? Object.keys(mp).length : 0;
        if(mp) out.sampleKeys=Object.keys(mp).slice(0,8);
      }}
      return JSON.stringify(out);
    }})()""", 25)
    print(f'\n【② PARAM_DRAWABLES】{v2}')

    v3 = ev("""(()=>{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      return JSON.stringify({drawableCount: core.getDrawableCount? core.getDrawableCount():null,
        cosNd: (typeof core.getDrawableCount==='function')? core.getDrawableCount():null});
    })()""", 20)
    print(f'\n【③ drawable 数】{v3}')

    print('\n' + '=' * 90)
    print('【定案】')
    print('=' * 90)
    print('''  `buildCosGeo` 的首个 return：
    `if(!rows.length || !map || !_cosNd) return [];`
  ⇒ 上面三个值哪个为空（0 / false / null），就是它断了。''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
