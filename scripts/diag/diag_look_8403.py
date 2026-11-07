#!/usr/bin/env python3
"""诊断：unify 模式下 ParamAngleX 为什么是 8.403（默认 25.21）。

## 假设
```
25.21 / 8.403 ≈ 3.0，正好等于「头增益 30 / 身增益 10」
⇒ 可能 unify 模式下 ParamAngleX 拿到的是 ParamBodyAngleX 的值
   （视线表里 ParamAngleX factor=30、ParamBodyAngleX factor=10，都为 axis X）
```

## 本脚本要读
```
① 视线表 `__l2LookTableNow()` 的实际内容（param / axis / factor）
② unify 模式下 core 里 6 个视线参数的**实际值**（不是只看 ParamAngleX）
③ `__l2ExtVals()` 里 _lookVals 的内容
④ 是否有别的通道在 commit 之后又写（读 __l2WriteCensus）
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
PREF = os.path.join(ROOT, '.diag', 'lookdiag')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_look_8403'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10590)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    pref = os.path.join(PREF, 'x')
    os.makedirs(pref, exist_ok=True)
    pe = pref.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8&unify=1'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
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
                    return '__EXC:' + str(det.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 96)
    print('① 视线表内容')
    print('=' * 96)
    r = ev("(()=>{ try{ return JSON.stringify(window.__l2LookTableNow?window.__l2LookTableNow():null); }"
           "catch(e){ return 'ERR'; } })()", 25)
    print(f'  {str(r)[:700]}')

    # 鼠标移到右侧
    ev("""(()=>{
      try{
        const w=document.getElementById('l2wrap');
        const r=w.getBoundingClientRect();
        const cx=r.left+r.width*0.92, cy=r.top+r.height*0.35;
        for(let i=0;i<3;i++){
          w.dispatchEvent(new PointerEvent('pointermove',
            {bubbles:true,cancelable:true,clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse'}));
        }
        return 1;
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    time.sleep(2.0)

    print('\n' + '=' * 96)
    print('② unify 模式下 6 个视线参数的实际值')
    print('=' * 96)
    r2 = ev("""(()=>{
      try{
        const c=window.__l2CoreRef();
        const out={};
        for(const n of ['ParamAngleX','ParamAngleY','ParamBodyAngleX','ParamBodyAngleY',
                        'ParamEyeBallX','ParamEyeBallY']){
          const i=c.getParameterIndex(n);
          out[n]=(i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null;
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r2}')

    print('\n' + '=' * 96)
    print('③ __l2ExtVals() 的值表')
    print('=' * 96)
    r3 = ev("(()=>{ try{ return JSON.stringify(window.__l2ExtVals?window.__l2ExtVals():null); }"
            "catch(e){ return 'ERR'; } })()", 25)
    print(f'  {str(r3)[:500]}')

    print('\n' + '=' * 96)
    print('④ _lookValsNow() 现算结果')
    print('=' * 96)
    r4 = ev("(()=>{ try{ return JSON.stringify(window.__l2LookValsNow?window.__l2LookValsNow():null); }"
            "catch(e){ return 'ERR'; } })()", 25)
    print(f'  {str(r4)[:500]}')

    print('\n' + '=' * 96)
    print('⑤ eyeT 实际值')
    print('=' * 96)
    r5 = ev("(()=>{ try{ return JSON.stringify(window.__eyeT||null); }catch(e){ return 'ERR'; } })()", 20)
    print(f'  {r5}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())