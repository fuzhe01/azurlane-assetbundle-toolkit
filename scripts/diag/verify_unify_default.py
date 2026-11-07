#!/usr/bin/env python3
"""验收 §319d：治本路径为默认 + `?unify=0` 可回退。

## 判据
```
① 默认（不带参数）：__l2Unify() === **true**（治本路径）
② ?unify=0        ：__l2Unify() === **false**（旧路径，可回退）
③ 两者视线幅度都必须 ≈25.21（差 <20%）⇒ 回退路径也正常
④ 默认模式记账里视线直写点必须**消失**（证明真的走 paramExec）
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'unifyd')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def session(suffix, port, tag):
    import chrome_tree
    import websocket
    import paths as P

    pref = os.path.join(PREF, tag)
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
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8&census=1{suffix}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return None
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
    time.sleep(3.5)

    out = {'tag': tag, 'unify': ev("(()=>{ try{ return !!(window.__l2Unify&&window.__l2Unify()); }"
                                   "catch(e){ return 'ERR'; } })()", 20)}
    JS_AX = ("(()=>{ try{ const c=window.__l2CoreRef();"
             "const i=c.getParameterIndex('ParamAngleX');"
             "return (i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null; }catch(e){ return 'ERR'; } })()")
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
      }catch(e){ return 'ERR'; }
    })()""", 25)
    time.sleep(1.8)
    out['ax'] = ev(JS_AX, 20)

    ev("(()=>{ try{ if(window.__l2WriteCensus){window.__l2WriteCensus.total=0;"
       "window.__l2WriteCensus.byCaller={};} return 1; }catch(e){ return 0; } })()", 20)
    time.sleep(1.8)
    r = ev("(()=>{ try{ return JSON.stringify(window.__l2WriteCensusRead?window.__l2WriteCensusRead():null); }"
           "catch(e){ return 'ERR'; } })()", 25)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    out['census_total'] = d.get('total')
    out['callers'] = d.get('topCallers') or []
    out['lookDirect'] = sum(v for k, v in (d.get('topCallers') or [])
                            if '_lookWrite' in str(k) or 'lookWrite' in str(k))

    if ws:
        ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_unify_default'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10600)
    a = ap.parse_args()

    a_ = Assert('unify default')
    print('=' * 96)
    print('验收 §319d：治本路径为默认 + ?unify=0 可回退')
    print('=' * 96)

    d0 = session('', a.port, 'dflt')
    d1 = session('&unify=0', a.port + 2, 'off')

    for d in (d0, d1):
        if d is None:
            a_.check('会话必须能起', {'d': d}, ok=False)
            a_.finish()
            return 2
        print(f'\ntag={d["tag"]}  unify={d["unify"]}  幅度={d["ax"]}  '
              f'记账 total={d["census_total"]}  视线直写={d["lookDirect"]}')
        for c in (d['callers'] or [])[:6]:
            print(f'    {c[1]:>6}  {str(c[0])[:96]}')

    a_.check('① 默认必须走治本路径（__l2Unify() === true）',
             {'unify': d0['unify']}, ok=(d0['unify'] is True))
    a_.check('② ?unify=0 必须回退（__l2Unify() === false）',
             {'unify': d1['unify']}, ok=(d1['unify'] is False))

    amp0, amp1 = d0['ax'], d1['ax']
    ok_amp = (isinstance(amp0, (int, float)) and isinstance(amp1, (int, float))
              and abs(amp0) > 0.5 and abs(amp1 - amp0) / abs(amp0) < 0.2)
    a_.check('③ 两条路径视线幅度必须一致（差 <20%）',
             {'default': amp0, 'unify0': amp1}, ok=ok_amp)

    a_.check('④ 默认模式下视线**直写点必须消失**（证明真的走 paramExec）',
             {'lookDirect': d0['lookDirect'], 'total': d0['census_total']},
             ok=(d0['lookDirect'] == 0))

    a_.check('④ 回退模式（?unify=0）下视线直写应**仍存在**（证明回退真的回退）',
             {'lookDirect': d1['lookDirect']},
             ok=(d1['lookDirect'] > 0))

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())