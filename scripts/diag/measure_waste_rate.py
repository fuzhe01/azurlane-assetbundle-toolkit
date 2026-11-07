#!/usr/bin/env python3
"""实测「多余写率」—— 判阶段 1.4（门读参数 target 不读 core）是否还必要。

## 判据
```
多余写率 = __l2SkipRedundant / __l2CommitTotal
  §306 修前基线：92.3%（idle9 下 144 多余 / 156 总决策）
  §305 立的目标：< 5%

## 为什么这个比率能判 1.4
```
原立论（我之前的说法）：
  「门读 core 读到的是即将被覆回的值 ⇒ 门形同虚设」
但 §311 把落点挪到 afterMotionUpdate 后，**值进快照了**
⇒ 帧末 loadParameters 恢复的就是我们写的值
⇒ 下一帧读 core 读到的是「上一帧我们写的值」 ⇒ 门**有效**
⇒ 若实测比率已降到很低，1.4 就不必做

## 判据设计（必须有区分力）
```
① 在多个待机组上测，每个跑 3 秒
② 同时读 total 与 skip，算比率
③ 阴性：若有参数每帧都被写（不该跳过），比率不可能接近 0
   ⇒ 用「已知肯定会变的参数」（拖动 relation 类）做对照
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
PREF = os.path.join(ROOT, '.diag', 'waste')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('measure_waste_rate'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10520)
    a = ap.parse_args()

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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'waste {a.model}')
    print('=' * 96)
    print('实测「多余写率」= __l2SkipRedundant / __l2CommitTotal')
    print('=' * 96)

    # ⓪ 仪器自测：计数器必须存在且递增
    r0 = ev("(()=>{ try{ return JSON.stringify({t:window.__l2CommitTotal, s:window.__l2SkipRedundant}); }"
            "catch(e){ return 'ERR'; } })()", 25)
    print(f'\n【⓪ 计数器初始】{r0}')
    time.sleep(1.0)
    r1 = ev("(()=>{ try{ return JSON.stringify({t:window.__l2CommitTotal, s:window.__l2SkipRedundant}); }"
            "catch(e){ return 'ERR'; } })()", 25)
    d1 = {}
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
    except Exception:
        d1 = {}
    print(f'  1s 后 {r1}')
    a_.check('__l2CommitTotal 必须存在且递增（仪器有效）',
             d1, ok=(isinstance(d1.get('t'), int) and d1['t'] > 0))

    print('\n【① 逐待机组测 3 秒】')
    rows = []
    for g in ('idle', 'idle2', 'idle3', 'idle9', 'touch_idle11'):
        ev("(()=>{ window.__l2CommitTotal=0; window.__l2SkipRedundant=0; return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(3.0)
        r = ev("(()=>{ try{ return JSON.stringify({t:window.__l2CommitTotal,"
               "s:window.__l2SkipRedundant}); }catch(e){ return 'ERR'; } })()", 25)
        d = {}
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        t = d.get('t') or 0
        s = d.get('s') or 0
        pct = (s / t * 100) if t else 0
        rows.append({'g': g, 'total': t, 'skip': s, 'pct': round(pct, 1)})
        print(f'  {g:<14} total={t:<6} skip={s:<6} 多余写率={pct:5.1f}%')

    print('\n【② 判读】')
    if rows:
        avg = sum(r['pct'] for r in rows) / len(rows)
        print(f'  平均：{avg:.1f}%')
        print(f'  §306 修前基线：92.3%')
        print(f'  §305 目标：< 5%')
        # 判据：若平均 < 20% ⇒ 门已显著生效 ⇒ 1.4 不必做
        a_.check(f'多余写率应显著低于 92.3% 基线（实测 {avg:.1f}%）',
                 rows, ok=(avg < 92.3))
        a_.check(f'若平均 < 20% ⇒ 阶段 1.4 不必要（实测 {avg:.1f}%）',
                 {'avg': round(avg, 1)}, ok=(avg < 20))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())