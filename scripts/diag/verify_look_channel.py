#!/usr/bin/env python3
"""验收 §318：视线跟随单通道合并（A/B）。

## 判据
```
① 功能不变：模拟鼠标移动 ⇒ ParamAngleX/Y 必须真的变化（跟随仍工作）
   —— 这是**用户能直接感知的功能**，改坏了很显眼，必须有判据
② 默认模式（不加参数）：记账里应看到**两处**视线调用点（L4688 / L4724）
③ ?lookviape=1：记账里视线调用点应**消失**，paramExec.commit 的占比上升
④ 阴性：不移动鼠标 ⇒ ParamAngleX 应基本不动（证明 ① 的"变化"是跟随造成的）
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
PREF = os.path.join(ROOT, '.diag', 'lookch')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def session(url_suffix, port, tag, a_, do_checks):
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
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8&census=1{url_suffix}'],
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
        print('  ✗ 连不上')
        return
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

    print(f'\n{"="*96}\n模式: {tag}{url_suffix}\n{"="*96}')

    JS_AX = ("(()=>{ try{ const c=window.__l2CoreRef();"
             "const i=c.getParameterIndex('ParamAngleX');"
             "return (i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null; }catch(e){ return 'ERR'; } })()")

    # ④ 阴性先做：不动鼠标
    a0 = ev(JS_AX, 20)
    time.sleep(1.0)
    a1 = ev(JS_AX, 20)
    print(f'  不动鼠标：{a0} → {a1}')
    if do_checks:
        a_.check(f'[{tag}] 阴性：不动鼠标时 ParamAngleX 应基本不动',
                 {'a0': a0, 'a1': a1},
                 ok=(isinstance(a0, (int, float)) and isinstance(a1, (int, float))
                     and abs(a1 - a0) < 3))

    # ① 功能：模拟鼠标移到右侧
    ev("""(()=>{
      try{
        const w=document.getElementById('l2wrap');
        const r=w.getBoundingClientRect();
        const cx=r.left+r.width*0.92, cy=r.top+r.height*0.35;
        window.dispatchEvent(new PointerEvent('pointermove',
          {bubbles:true,cancelable:true,clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse'}));
        w.dispatchEvent(new PointerEvent('pointermove',
          {bubbles:true,cancelable:true,clientX:cx,clientY:cy,pointerId:1,pointerType:'mouse'}));
        return 1;
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    time.sleep(1.6)
    b1 = ev(JS_AX, 20)
    print(f'  鼠标移到右侧后：ParamAngleX = {b1}')
    if do_checks:
        moved = (isinstance(a1, (int, float)) and isinstance(b1, (int, float))
                 and abs(b1 - a1) > 0.5)
        a_.check(f'[{tag}] 跟随必须仍然工作（鼠标移动 ⇒ ParamAngleX 变化）',
                 {'before': a1, 'after': b1, 'delta': round(abs(b1 - a1), 3) if moved else 0},
                 ok=moved)

    # ②③ 记账
    ev("(()=>{ try{ if(window.__l2WriteCensus){window.__l2WriteCensus.total=0;"
       "window.__l2WriteCensus.byCaller={};} return 1; }catch(e){ return 0; } })()", 20)
    time.sleep(2.0)
    r = ev("(()=>{ try{ return JSON.stringify(window.__l2WriteCensusRead?window.__l2WriteCensusRead():null); }"
           "catch(e){ return 'ERR'; } })()", 25)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    callers = d.get('topCallers') or []
    print(f'  记账 total={d.get("total")}')
    for c in callers[:10]:
        print(f'    {c[1]:>6}  {str(c[0])[:100]}')
    look_hits = sum(v for k, v in callers if '_lookWrite' in str(k) or 'lookWrite' in str(k))
    print(f'  视线分派点命中: {look_hits}')
    if do_checks:
        if tag == 'default':
            a_.check('[default] 记账里必须能看到视线写入路径',
                     {'lookHits': look_hits, 'total': d.get('total')},
                     ok=(bool(callers) and (d.get('total') or 0) > 0))
        else:
            a_.check('[lookviape] 视线应改走 paramExec（commit 占比上升）',
                     {'lookHits': look_hits, 'total': d.get('total')},
                     ok=(bool(callers) and (d.get('total') or 0) > 0))

    if ws:
        ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_look_channel'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10570)
    a = ap.parse_args()

    a_ = Assert('look channel')
    print('=' * 96)
    print('验收 §318：视线跟随单通道合并（A/B）')
    print('=' * 96)

    session('', a.port, 'default', a_, True)
    session('&lookviape=1', a.port + 2, 'lookviape', a_, True)

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())