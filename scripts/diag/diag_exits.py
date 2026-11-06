#!/usr/bin/env python3
"""诊断：`__l2IdleAutoState` / `__l2GetTouchPart` 出口为什么没注册。

## 现象（`verify_idle_auto.py` 实测）
```
__l2IdleAutoState: null        ← 出口不存在
getTouchPart: 'no-fn'          ← 刚才探的是 window.GetTouchPart（探针错），但出口也要确认
```

## 可能原因
```
A) 出口注册代码在 `renderLive2D` 内，但那段**根本没执行到**（提前 return / 异常）
B) 注册语句被插在错误位置（比如 `mainIdleGroups` 之后的 `};` 不是函数结束）
C) 注册发生时机晚于探针（探针在 init 后 3.5s 就查，应该够）
```
## 本脚本
```
① 检查 window 上所有 `__l2*` 出口，看哪些在、哪些不在
② 直接读源码里出口注册的位置与其外层结构
```
"""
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
PREF = os.path.join(ROOT, '.diag', 'exitdiag')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10462', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10462/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=120):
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
    time.sleep(4.0)

    print('=' * 88)
    print('window 上的 __l2* 出口清单')
    print('=' * 88)
    r = ev("""(()=>{
      try{
        const keys=Object.keys(window).filter(k=>k.indexOf('__l2')===0).sort();
        const out={};
        for(const k of keys){
          const v=window[k];
          out[k]= (typeof v==='function')? 'fn' : (typeof v);
        }
        return JSON.stringify({n:keys.length, out});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  共 {d.get("n")} 个')
    out = d.get('out') or {}
    for k in ('__l2GetTouchPart', '__l2ArmIdleAuto', '__l2IdleAutoState'):
        print(f'  {k:<24} = {out.get(k, "(缺)")}')

    print('\n' + '=' * 88)
    print('打印全部（找可疑缺失）')
    print('=' * 88)
    ks = sorted(out.keys())
    for i in range(0, len(ks), 4):
        print('  ' + '  '.join(f'{k}={out[k]}' for k in ks[i:i+4]))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
