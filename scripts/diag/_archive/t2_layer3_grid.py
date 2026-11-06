#!/usr/bin/env python3
"""T2 第三层定位：`ShoseOff=0`（穿鞋）时第二只鞋（drawable 612）是否可见。

## 616c61b 的实测记录
```
穿鞋+P352=0 只有 194/195；穿鞋+P352=1 三件全可见；脱鞋时三件全隐藏
全 582 参数扫描，只有 Param352 能把 612 的 opacity 从 0 变 1
```
⇒ **`ShoseOff=0` 时必须 `Param352=1`**，否则「穿上了但只有一只鞋」。

## 判据（四格）
| ShoseOff | Param352 | 612 opacity | 期望 |
|---|---|---|---|
| 0 | 0 | ? | 应 0（少一只鞋 = 用户报的 bug）|
| 0 | 1 | ? | 应 1（两只齐全）|
| 1 | 0 | ? | ? |
| 1 | 1 | ? | ? |

**必须冻结姿态**，否则呼吸/物理让读数漂。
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
PREF = os.path.join(ROOT, '.diag', 't2l3')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10106)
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'T2 第三层：ShoseOff × Param352 四格（{a.model}）')
    print('=' * 92)

    # 冻结：停 motion / 呼吸 / 物理
    fr = ev("""(()=>{
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const mm=im.motionManager; const done=[];
      try{ if(mm&&mm.groups){ if(!mm.__idleBak) mm.__idleBak=mm.groups.idle;
            mm.groups.idle='__hz_frozen__'; done.push('idleOff'); } }catch(e){}
      try{ if(mm){ mm.queueManager.stopAllMotions(); mm.state.reset&&mm.state.reset(); } done.push('mot'); }catch(e){}
      try{ if(typeof im.updateNaturalMovements==='function'){
            im.updateNaturalMovements=function(){}; done.push('breath'); } }catch(e){}
      try{ if(im.physics&&typeof im.physics.reset==='function'){ im.physics.reset(); done.push('phys'); } }catch(e){}
      return done.join(',');
    })()""", 30)
    print(f'\n  冻结: {fr}')

    # 底噪闸：冻结后同态连测两次应完全相同
    def read612():
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const i=c.getDrawableIndex('ArtMesh612');
          return JSON.stringify({op612: i>=0? +(c.getDrawableOpacity(i)).toFixed(4) : null,
            idx:i});
        })()""", 20)

    print(f'\n【底噪闸】连测两次')
    print(f'  {read612()}')
    time.sleep(0.4)
    print(f'  {read612()}')

    print(f'\n【逐格测】')
    print(f'  {"ShoseOff":<10}{"Param352":<10}{"op(194)":<10}{"op(195)":<10}{"op(612)":<10}')
    print('  ' + '-' * 50)

    for so in (0, 1):
        for p352 in (0, 1):
            r = ev("""(()=>{
              const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
              try{ c.setParameterValueById('ShoseOff', %d); }catch(e){}
              try{ c.setParameterValueById('Param352', %d); }catch(e){}
              try{
                const a=c.getParameterIndex('ShoseOff'), b=c.getParameterIndex('Param352');
                if(c._savedParameters){
                  if(a>=0) c._savedParameters[a]=%d;
                  if(b>=0) c._savedParameters[b]=%d;
                }
              }catch(e){}
              c.update();
              const o={};
              for(const nm of ['ArtMesh194','ArtMesh195','ArtMesh612']){
                const i=c.getDrawableIndex(nm);
                o[nm]= i>=0? +(c.getDrawableOpacity(i)).toFixed(4) : null;
              }
              return JSON.stringify(o);
            })()""" % (so, p352, so, p352), 30)
            try:
                j = json.loads(r) if isinstance(r, str) else {}
            except Exception:
                j = {}
            v194 = j.get('ArtMesh194'); v195 = j.get('ArtMesh195'); v612 = j.get('ArtMesh612')
            print(f'  {so:<10}{p352:<10}{str(v194):<10}{str(v195):<10}{str(v612):<10}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · `ShoseOff=0, Param352=0` 时 612=0 ⇒ **正是用户报的「穿上了但只有一只鞋」**
  · `ShoseOff=0, Param352=1` 时 612=1 ⇒ 两只齐全 ⇒ **这就是修法**
  · 若 drawable 名不是 `ArtMesh612`，需要先查真实名字''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
