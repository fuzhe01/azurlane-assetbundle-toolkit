#!/usr/bin/env python3
"""用 part opacity 测 Stock2 驱动集（上版用 drawable opacity，测法可能不对）。

## 为什么改测法
上一版：`core.getDrawableOpacity(i)` 在 Stock2 0→1 时 **842 件全无变化**。
但项目已记录「参数 → 部件」的正确读法是 **part opacity**（`drawable.parentPartIndex` 跳一层）。
而且本模型的 drawable 名是 `ArtMesh*`，part 名是 `Part264 = 全丝袜` —— 两者靠
`drawable.parentPartIndex[i] → partId` 关联。

## 判据
1. 列出「丝袜/腿/足」相关 part 的索引
2. 设 Stock2 0→1，读这些 part 的 opacity，看哪些变
3. 同时读所有 part 的 opacity，统计总变化数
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
PREF = os.path.join(ROOT, '.diag', 'ppart')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('part_opacity_drives'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='Stock2')
    ap.add_argument('--port', type=int, default=9958)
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
                        '--window-size=1400,950',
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

    def ev(expr, t=45):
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
                    return '__EXC:' + str(det.get('description') or '')[:130]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 92)
    print(f'{a.model} / {a.param} —— part opacity 驱动集')
    print('=' * 92)

    print(f'\n【1】part 结构')
    v1 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const m=c._model;
      const pids=(m&&m.parts&&m.parts.ids)||[];
      const parent=(m&&m.drawables&&m.drawables.parentPartIndex)||[];
      return JSON.stringify({partN:pids.length, drawableN:parent.length,
                             head:pids.slice(0,6)});
    })()""", 20)
    print(f'  {v1}')

    print(f'\n【2】设 {a.param} 0→1，逐 part 读 opacity')
    v2 = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const m=c._model;
      const pids=(m&&m.parts&&m.parts.ids)||[];
      const si=c.getParameterIndex('{a.param}');
      if(si<0) return JSON.stringify({{err:'no {a.param}'}});

      const readParts=()=>{{
        const o=[];
        for(let i=0;i<pids.length;i++){{
          try{{ o.push(+c.getPartOpacityByIndex(i)); }}catch(e){{ o.push(null); }}
        }}
        return o;
      }};
      c.setParameterValueById('{a.param}',0);
      const A=readParts();
      c.setParameterValueById('{a.param}',1);
      const B=readParts();
      const diff=[];
      for(let i=0;i<pids.length;i++){{
        if(A[i]!==null && B[i]!==null && Math.abs(A[i]-B[i])>0.01)
          diff.push({{part:pids[i], i, a:A[i], b:B[i]}});
      }}
      return JSON.stringify({{partN:pids.length, changed:diff.length, list:diff.slice(0,15)}});
    }})()""", 45)
    print(f'  {str(v2)[:640]}')

    print(f'\n【3】丝袜/腿/足 相关 part 的索引与当前值')
    v3 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const m=c._model;
      const pids=(m&&m.parts&&m.parts.ids)||[];
      const want=['Part264','Part266','Part137','Part142','Part96','Part117','Part237'];
      const o={};
      for(const nm of want){
        const ix=pids.indexOf(nm);
        o[nm]= ix>=0? {i:ix, op:+c.getPartOpacityByIndex(ix)} : null;
      }
      return JSON.stringify(o);
    })()""", 30)
    print(f'  {str(v3)[:520]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
