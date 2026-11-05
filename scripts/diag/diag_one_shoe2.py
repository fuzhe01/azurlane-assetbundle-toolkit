#!/usr/bin/env python3
"""细查「一只鞋」：这 6 个 ShoseOff 驱动图元的**父子关系与可见性**。

## 为什么往这个方向查
```
前面已排除：
  · ShoseOff 的值：4 个待机组下都是 0（初值），pin=null，无残留
  · state_sets 钉住：pin=null
  · 残留：切到不驱动它的组（idle9/idle3）值也不变
⇒ 「一只鞋」不是参数问题，只能在**图元可见性**层
```
## 本脚本查
```
① 这 6 个 drawable 的 parentPartIndex（左右鞋可能挂在不同 parent）
② 它们的 opacity 在 ShoseOff=0 下分别是多少（已知 [1,1,1,0,0,1]）
③ parent 的 opacity 是否把它们压掉了一部分
④ 「0 时的 4 个可见」是否其实是「右脚鞋 + 左脚鞋」两组，但其中一组被 parent 挡住
```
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'oneshoe2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10396)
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
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=90):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 92)
    print(f'细查「一只鞋」：ShoseOff 驱动图元的父子与可见性（{a.model}）')
    print('=' * 92)

    r = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex('ShoseOff');
        const n=c.getDrawableCount();
        const info=[];
        for(let i=0;i<n;i++){
          try{
            const nm=String(c.getDrawableId(i));
            if(!/ArtMesh25[5-8]|ArtMesh676|ArtMesh315/.test(nm)) continue;
            const op=+c.getDrawableOpacity(i).toFixed(4);
            const pp=(typeof c.getDrawableParentPartIndex==='function')? c.getDrawableParentPartIndex(i) : null;
            info.push({idx:i, name:nm, op:op, parentPart:pp,
              ord:(typeof c.getDrawableRenderOrder==='function')? c.getDrawableRenderOrder(i) : null});
          }catch(e){}
        }
        /* parts 清单（用于判 parent 的可见性） */
        const parts=[];
        if(typeof c.getPartCount==='function'){
          for(let j=0;j<c.getPartCount();j++){
            try{ parts.push({idx:j, id:String(c.getPartId(j)),
              op:+c.getPartOpacity(j).toFixed(4)}); }catch(e){}
          }
        }
        return JSON.stringify({n:n, drawables:info, partsN:parts.length, parts:parts});
      }catch(e){ return 'ERR:'+e; }
    })()""", 60)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  总 drawable {d.get("n")}  parts {d.get("partsN")}')
    print('\n  这 6 个图元:')
    for x in (d.get('drawables') or []):
        print(f'    {x}')

    print('\n【全部 parts（找鞋相关的）】')
    for p in (d.get('parts') or []):
        nm = str(p.get('id') or '')
        if any(k in nm.lower() for k in ('shoe', 'shose', 'foot', 'leg', 'feet')) \
           or p.get('op', 1) < 0.99:
            print(f'    {p}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
