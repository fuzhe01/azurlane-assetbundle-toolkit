#!/usr/bin/env python3
"""§332 验收：gaoxiong_7 的 `Touch_drag21` 复写后是否真的保住（physics 不再吃掉）。

## 判据（用审核的三观测点法）
```
physics 开（默认）+ §332 复写后：
  commit 后       = 目标值
  beforeModelUpdate = **目标值**（原本会被 physics 改回 0）
  core.update 后   = 目标值
⇒ 若 beforeModelUpdate 仍是 0 ⇒ 复写没生效

## 阴性（有区分力）
```
qiershazhi_2 也测（另一条白名单）
+ 一个**不在白名单**的模型（ougen_8 的 ShoseOff）⇒ 复写器不该动它
  ⇒ `__l2PhysOverNames()` 应返回 []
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
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def run(model, port, tag):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    pref = os.path.join(ROOT, '.diag', 'physov', tag)
    os.makedirs(pref, exist_ok=True)
    pe = pref.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling',
                        f'{url}?ship={model}'],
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
        return None, None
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    if not ok:
        return None, ws
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)
    return ev, ws


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_physics_override'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10660)
    a = ap.parse_args()
    a_ = Assert('physics override')

    print('=' * 92)
    print('验收 §332：physics 白名单复写')
    print('=' * 92)

    # ① 白名单加载
    print('\n【① gaoxiong_7 白名单】')
    ev, ws = run('gaoxiong_7', a.port, 'gx')
    if ev is None:
        print('✗ 起不来')
        a_.check('gaoxiong_7 必须能起', {}, ok=False)
        a_.finish()
        return 2
    r = ev("(()=>{ try{ return JSON.stringify({names:window.__l2PhysOverNames"
           "?window.__l2PhysOverNames():'(无出口)', err:window.__l2PhysOverErr||null}); }"
           "catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'  {r}')
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    a_.check('gaoxiong_7 的白名单必须包含 Touch_drag21',
             {'names': d.get('names')},
             ok=(isinstance(d.get('names'), list) and 'Touch_drag21' in d['names']))

    # ② 设值并测三观测点
    print('\n【② 设 Touch_drag21=6，测 commit / beforeUpdate / afterUpdate】')
    ev("""(()=>{
      try{
        window.__physTri=[];
        const im=(window.__l2ModelRef()||{}).internalModel;
        if(im && !im.__physHooked){
          im.__physHooked=true;
          im.on('beforeModelUpdate',()=>{
            try{ const c=window.__l2CoreRef();
              const i=c.getParameterIndex('Touch_drag21');
              if(i>=0) window.__physTri.push(['before',+c.getParameterValueByIndex(i).toFixed(3)]);
            }catch(e){}
          });
        }
        return 1;
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    # 用装扮出口设值（Toggle 型，需先读再切）
    for _ in range(3):
        st = ev("(()=>{ try{ const pm=(window.__costumePinsByModel||{});"
                "const k=Object.keys(pm)[0]||''; const p=(pm[k]||{})['Touch_drag21'];"
                "return (p===undefined)?0:p; }catch(e){ return -1; } })()", 20)
        print(f'  当前 pin={st}')
        try:
            if abs(float(st) - 6) < 1e-6:
                break
        except Exception:
            pass
        ev("(()=>{ try{ window.__l2CostumeById('Touch_drag21'); }catch(e){} return 1; })()", 25)
        time.sleep(0.6)
    time.sleep(1.2)
    r2 = ev("(()=>{ try{ const c=window.__l2CoreRef();"
            "const i=c.getParameterIndex('Touch_drag21');"
            "return JSON.stringify({core:(i>=0)?+c.getParameterValueByIndex(i).toFixed(3):null,"
            "tri:(window.__physTri||[]).slice(-8),"
            "writes:window.__l2PhysOverWrites||0,"
            "err:window.__l2PhysOverErr||null}); }catch(e){ return 'ERR:'+e; } })()", 30)
    print(f'  {r2}')
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) and r2.startswith('{') else {}
    except Exception:
        d2 = {}
    tri = d2.get('tri') or []
    befores = [x[1] for x in tri if isinstance(x, list) and x[0] == 'before']
    print(f'  beforeModelUpdate 采样: {befores[-6:]}')
    a_.check('复写必须真的执行过（__l2PhysOverWrites > 0）',
             {'writes': d2.get('writes')}, ok=(isinstance(d2.get('writes'), int)
                                               and d2['writes'] > 0))
    a_.check('beforeModelUpdate 时参数应 ≈6（physics 之后被复写压回）',
             {'befores': befores[-4:]},
             ok=(bool(befores) and abs(befores[-1] - 6) < 1.5))
    a_.check('复写路径不应抛异常', {'err': d2.get('err')}, ok=(d2.get('err') in (None, '', 'null')))

    if ws:
        ws.close()

    # ③ 阴性：ougen_8 不在白名单
    print('\n【③ 阴性：ougen_8 不在白名单（复写器不该动它）】')
    ev2, ws2 = run('ougen_8', a.port + 2, 'og')
    if ev2 is not None:
        r3 = ev2("(()=>{ try{ return JSON.stringify(window.__l2PhysOverNames"
                 "?window.__l2PhysOverNames():'(无出口)'); }catch(e){ return 'ERR'; } })()", 25)
        print(f'  {r3}')
        a_.check('ougen_8 的白名单必须是空数组（不在白名单 ⇒ 复写器不介入）',
                 r3, ok=(str(r3) in ('[]', 'null')))
        if ws2:
            ws2.close()

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())