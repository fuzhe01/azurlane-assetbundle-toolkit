#!/usr/bin/env python3
"""查 ougen_8 的真实 drawable/part 命名，以及 Stock2 到底驱动哪些件。

## 上一版仪器错误
从 `c3212bb` 抄了 `d733` / `d735` / `d461` / `d609` 四个名字，
但 `getDrawableIndex('d733')` 在本仓库产物里返回 -1 ⇒ 全部 null。
**⇒ 名字来源是别的产物版本，不能跨版本引用。**

## 本版做法
1. 列真实 drawable id / part id
2. **用运行时 API 实测**：设 Stock2 → 逐件读 opacity，找出真正变化的件
   （不靠抄旧记录的名字）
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
PREF = os.path.join(ROOT, '.diag', 'oname')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ougen8_stock2_drives'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9956)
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
                    det = (r['exceptionDetails'].get('exception') or {})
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
    print(f'ougen_8 命名与 Stock2 实际驱动集')
    print('=' * 92)

    print(f'\n【1】total 计数')
    v = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const ids=(c._model&&c._model.parameters&&c._model.parameters.ids)||[];
      const dcount=c.getDrawableCount?c.getDrawableCount():null;
      return JSON.stringify({paramN:ids.length, drawableN:dcount});
    })()""", 20)
    print(f'  {v}')

    print(f'\n【2】drawable id 前 12 个（真实命名）')
    v2 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const m=c._model;
      const ids=(m&&m.drawables&&m.drawables.ids)||[];
      return JSON.stringify(ids.slice(0,12));
    })()""", 20)
    print(f'  {v2}')

    print(f'\n【3】Stock2 驱动集（设 0→1，逐 drawable 读 opacity）')
    v3 = ev("""(()=>{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const mdl=c._model;
      const dids=(mdl&&mdl.drawables&&mdl.drawables.ids)||[];
      const si=c.getParameterIndex('Stock2');
      if(si<0) return JSON.stringify({err:'no Stock2'});

      const read=()=>{
        const o=[];
        for(let i=0;i<dids.length;i++){
          try{ o.push(+c.getDrawableOpacity(i)); }catch(e){ o.push(null); }
        }
        return o;
      };
      c.setParameterValueById('Stock2',0);
      const a=read();
      c.setParameterValueById('Stock2',1);
      const b=read();
      const diff=[];
      for(let i=0;i<dids.length;i++){
        if(a[i]!==null && b[i]!==null && Math.abs(a[i]-b[i])>0.01)
          diff.push({id:dids[i], i, a:a[i], b:b[i]});
      }
      return JSON.stringify({n:dids.length, changed:diff.length, list:diff.slice(0,20)});
    })()""", 40)
    print(f'  {str(v3)[:600]}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
