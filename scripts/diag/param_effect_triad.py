#!/usr/bin/env python3
"""确认 Stock2 设值是否真的保持（而不是被每帧写回）。

## 上一版的疑点
`setParameterValueById('Stock2',0)` → 读 parts → `setParameterValueById('Stock2',1)` → 读 parts
**两次都 changed=0**。可能：
| # | 原因 |
|---|---|
| A | 设值被某处每帧写回（同一 evaluate 内不应该，但要确认读回值）|
| B | Stock2 驱动的是**顶点**不是 opacity |
| C | 需要 `core.update()` 之后效果才体现 |

## 判据
直接读设定后的 `getParameterValueByIndex(si)`，并对比**顶点**变化。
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
PREF = os.path.join(ROOT, '.diag', 'stk2')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('param_effect_triad'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='Stock2')
    ap.add_argument('--port', type=int, default=9960)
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

    def ev(expr, t=60):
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

    pn = a.param
    print('=' * 92)
    print(f'{a.model} / {pn} —— 设值保真性 + 顶点驱动')
    print('=' * 92)

    print(f'\n【1】设值保真（同一 evaluate 内 set→update→读）')
    v1 = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const si=c.getParameterIndex('{pn}');
      if(si<0) return JSON.stringify({{err:'no {pn}'}});
      const lo=+c.getParameterMinimumValue(si), hi=+c.getParameterMaximumValue(si);
      c.setParameterValueById('{pn}',0); c.update();
      const at0=+c.getParameterValueByIndex(si);
      c.setParameterValueById('{pn}',1); c.update();
      const at1=+c.getParameterValueByIndex(si);
      return JSON.stringify({{lo,hi,at0,at1}});
    }})()""", 30)
    print(f'  {v1}')

    print(f'\n【2】顶点变化（全 842 个 drawable 的顶点位置）')
    v2 = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const si=c.getParameterIndex('{pn}');
      const dn=c.getDrawableCount();
      const readV=()=>{{
        const out=[];
        for(let i=0;i<dn;i++){{
          try{{
            const p=c.getDrawableVertexPositions(i);
            let s=0;
            for(let k=0;k<p.length;k++) s+=Math.abs(p[k]);
            out.push(s);
          }}catch(e){{ out.push(null); }}
        }}
        return out;
      }};
      c.setParameterValueById('{pn}',0); c.update();
      const A=readV();
      c.setParameterValueById('{pn}',1); c.update();
      const B=readV();
      let n=0, tot=0;
      for(let i=0;i<dn;i++){{
        if(A[i]===null||B[i]===null) continue;
        tot++;
        if(Math.abs(A[i]-B[i])>0.01) n++;
      }}
      return JSON.stringify({{drawableN:dn, compared:tot, vertexChanged:n}});
    }})()""", 60)
    print(f'  {v2}')

    print(f'\n【3】可见性变化（getDrawableDynamicFlagIsVisible）')
    v3 = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const si=c.getParameterIndex('{pn}');
      const dn=c.getDrawableCount();
      const readVis=()=>{{
        const o=[];
        for(let i=0;i<dn;i++){{
          try{{ o.push(c.getDrawableDynamicFlagIsVisible(i)?1:0); }}catch(e){{ o.push(null); }}
        }}
        return o;
      }};
      c.setParameterValueById('{pn}',0); c.update();
      const A=readVis();
      c.setParameterValueById('{pn}',1); c.update();
      const B=readVis();
      let n=0;
      const list=[];
      for(let i=0;i<dn;i++){{
        if(A[i]!==null&&B[i]!==null&&A[i]!==B[i]){{ n++; if(list.length<10) list.push(i); }}
      }}
      return JSON.stringify({{visibleChanged:n, sample:list}});
    }})()""", 60)
    print(f'  {v3}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 【1】at0=0 且 at1=1 ⇒ 设值保真，问题在「这个参数不影响画面」
  · 【2】vertexChanged>0 ⇒ 它驱动**顶点**（形变），不是显隐
  · 【3】visibleChanged>0 ⇒ 它驱动**显隐**''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
