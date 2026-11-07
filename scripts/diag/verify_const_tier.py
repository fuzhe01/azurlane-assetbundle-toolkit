#!/usr/bin/env python3
"""§348 验收 const 档：必须在**双向可判**的模型上证明「const ⇒ pin 赢」。

## 审核给的样本（曲线值 ≠ 目标值 ⇒ 有区分力）
```
suweiaitongmeng_3  touch_idle8   touch_drag19  **want=0, 曲线恒 1**
   ⇒ pin 赢 ⇒ 观测 0；让路 ⇒ 观测 1     ← 天然双向
lafeiii_3          touch_drag3   touch_drag1   **want=1, 曲线恒 0**
   ⇒ pin 赢 ⇒ 观测 1；让路 ⇒ 观测 0     ← 天然双向
```
**⇒ 若这两条都能观测到 want 值 ⇒ 证明「const ⇒ pin 赢」在真机上成立。**

## 为什么必须用这两条
```
ougen_8 的 3 条 state_sets **全是 anim 曲线** ⇒ const 档在 ougen_8 **无法验证**
（我上一轮以为「全库没有 const 档样本」—— 审核扫全库证明有 **43 条**）
其余 41 条 const 样本的「曲线值 = 目标值」⇒ 观测相同 ⇒ 无区分力，只能验「不崩」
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

# (model, 动作组, 参数, 期望观测值, 曲线常数)
CASES = [
    ('suweiaitongmeng_3', 'touch_idle8', 'touch_drag19', 0, 1),
    ('lafeiii_3', 'touch_drag3', 'touch_drag1', 1, 0),
]


def run_case(case, port):
    model, group, param, want, curve = case
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'constchk_{int(time.time())}_{port}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{url}?ship={model}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return None, None
    mid = [0]

    def ev(expr, t=150):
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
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
    if probe_guard and not probe_guard.acquire('verify_const_tier'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10700)
    a = ap.parse_args()

    a_ = Assert('const tier: pin wins')
    print('=' * 92)
    print('验收 §348：const 档必须 pin 赢（双向可判样本）')
    print('=' * 92)

    for idx, case in enumerate(CASES):
        model, group, param, want, curve = case
        print(f'\n【案例{idx+1}】{model} / {group} / {param}  want={want} 曲线常数={curve}')
        ev, ws = run_case(case, a.port + idx * 2)
        if ev is None:
            a_.check(f'{model} 必须能起', {}, ok=False)
            continue

        # 确认曲线性质表里是 const
        rn = ev("(()=>{ try{ return String((window.__l2CurveNatureOf||function(){return 'no-exit';})"
                "(%s,%s,%s)); }catch(e){ return 'ERR'; } })()"
                % (json.dumps(group), json.dumps(param), json.dumps(model)), 25)
        print(f'  曲线性质: {rn}')
        a_.check(f'{model}: 性质表必须是 const', {'v': rn}, ok=(str(rn) == 'const'))

        # 播动作，等回待机组，读参数
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
           % json.dumps(group), 25)
        # 按状态等（审核给的更硬判据：cur ∈ idleSet 且 priority===0）
        dl = time.time() + 30
        cur = ''
        while time.time() < dl:
            r = ev("""(()=>{ try{
              const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
              return JSON.stringify({cur:String((mm.state&&mm.state.currentGroup)||''),
                                    prio:(mm.state&&mm.state.currentPriority)||0});
            }catch(e){ return 'ERR'; } })()""", 25)
            try:
                d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
            except Exception:
                d = {}
            cur = d.get('cur') or ''
            if cur and ('idle' in cur or 'main' in cur or 'home' in cur) and (d.get('prio') or 0) == 0:
                break
            time.sleep(0.8)
        print(f'  回待机组: cur={cur}')

        # 读 core 原始数组（不过 JSON.stringify）
        rv = ev("""(()=>{ try{
          const c=window.__l2CoreRef();
          const i=c.getParameterIndex(%s);
          if(i<0) return 'no-param';
          const raw=c._model&&c._model.parameters&&c._model.parameters.values;
          const rawV=(raw&&raw[i]!==undefined)?raw[i]:null;
          return JSON.stringify({raw:(typeof rawV==='number')?+rawV.toFixed(3):null,
                                 nan:!!(typeof rawV==='number' && Number.isNaN(rawV)),
                                 fromGet:+c.getParameterValueByIndex(i).toFixed(3)});
        }catch(e){ return 'ERR:'+e; } })()""" % json.dumps(param), 30)
        print(f'  参数读数: {rv}')
        dd = {}
        try:
            dd = json.loads(rv) if isinstance(rv, str) and rv.startswith('{') else {}
        except Exception:
            dd = {}
        a_.check(f'{model}: 观测值必须 == want({want}) 而非曲线值({curve})',
                 dd, ok=(dd.get('raw') is not None and abs((dd.get('raw') or 0) - want) < 0.5))
        a_.check(f'{model}: 不得是 NaN', dd, ok=(dd.get('nan') is False))

        if ws:
            ws.close()

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())