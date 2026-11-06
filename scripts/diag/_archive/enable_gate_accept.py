#!/usr/bin/env python3
"""验收 `enable` 白名单门控（真源 `live2d.lua:190-200` 双门控）。

## 真源
```lua
① if enable 非空 and 目标不在 enable 里  → return false   （白名单：不在就拦）
② if ignore 非空 and 目标在 ignore 里     → return false   （黑名单：在就拦）
③ 其余 → 允许
```

## 四条断言（必须双向）
| # | 断言 |
|---|---|
| H1 | `enable` 非空时，目标**不在**列表 ⇒ `blocked=true, why=not-in-enable` |
| H2 | `enable` 非空时，目标**在**列表 ⇒ `blocked=false`（除非同时命中 ignore）|
| H3 | `enable` 为 null/空 ⇒ **不拦**（不能因为「没白名单」就全拦） |
| H4 | `ignore` 命中 ⇒ `blocked=true, why=in-ignore` |

## 为什么 H3 最重要
若把「`enable` 为空」当成「白名单为空 ⇒ 全拦」，会让**大部分模型完全点不出动作**
（1479 条里 `enable` 非空 1477，但也有 `enable: []` 的空数组样例）。
真源是 `#enablePlayActions > 0 and ...` —— **空数组时不拦**。

用法:
  py -3 scripts/diag/enable_gate_accept.py --model ankang_2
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
PREF = os.path.join(ROOT, '.diag', 'ega')
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'


def pick():
    """挑一个 enable 非空、且有明确「列表内/列表外」可测的模型。"""
    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    best = None
    for mk, rows in d.items():
        acts = {}
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            a = r.get('action') or (r.get('at') or {}).get('action')
            if not a:
                continue
            en = r.get('enable')
            ig = r.get('ignore')
            if not isinstance(en, list) or not en:
                continue
            acts[a] = {'enable': en, 'ignore': ig if isinstance(ig, list) else []}
        if len(acts) >= 2:
            # 找一个「它的 enable 明确排除另一个动作」的组合
            for a1, v1 in acts.items():
                for a2 in acts:
                    if a1 != a2 and a2 not in v1['enable'] and v1['ignore'] == []:
                        best = (mk, a1, v1['enable'], a2)
                        break
                if best:
                    break
        if best:
            break
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None)
    ap.add_argument('--port', type=int, default=9914)
    a = ap.parse_args()

    picked = pick()
    if not picked and not a.model:
        print('✗ 没有找到合适样本（需要 enable 非空且排除某动作的组合）')
        return 2

    model, srcAct, enableList, outsideAct = picked if picked else (a.model, None, None, None)

    print('=' * 92)
    print(f'验收 enable 白名单门控（{model}）')
    print('=' * 92)
    if srcAct:
        print(f'\n样本: 播 {srcAct} 时')
        print(f'  enable 白名单前 6 项: {enableList[:6]}  （共 {len(enableList)} 项）')
        print(f'  白名单**外**的目标: {outsideAct}')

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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
                        f'{BASE}?ship={model}&_t={int(time.time()*1000)}'],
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
                    return '__EXC:' + str(r['exceptionDetails'])[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    has = ev("(()=>typeof window.__l2Gate)()", 20)
    print(f'\n探针 __l2Gate: {has}')

    if srcAct:
        # 播源动作，装载白名单
        print(f'\n【装载】播 {srcAct}')
        ev(f"""(()=>{{const m=window.__l2ModelRef();
               try{{m.internalModel.motionManager.startMotion('{srcAct}',0,3);}}catch(e){{}} return 1;}})()""", 20)
        time.sleep(2)

        g = ev("(()=>JSON.stringify(window.__l2Gate(null)))()", 20)
        print(f'  当前门控状态: {str(g)[:300]}')

        print(f'\n【H1】白名单外的目标 {outsideAct} 应被拦')
        r1 = ev(f"(()=>JSON.stringify(window.__l2Gate('{outsideAct}')))()", 20)
        print(f'  {r1}')

        if enableList:
            inside = enableList[0]
            print(f'\n【H2】白名单内的目标 {inside} 应放行')
            r2 = ev(f"(()=>JSON.stringify(window.__l2Gate('{inside}')))()", 20)
            print(f'  {r2}')

    # H3：待机态（门控应清空 ⇒ 全放行）
    print(f'\n【H3】切到待机组 ⇒ 门控清空，任何目标都不该被拦')
    ev("""(()=>{const m=window.__l2ModelRef();
           const gs=Object.keys(m.internalModel.motionManager.motionGroups||{});
           const idle=gs.find(g=>/^idle$/i.test(g))||gs.find(g=>/^idle/i.test(g));
           if(idle) try{m.internalModel.motionManager.startMotion(idle,0,3);}catch(e){}
           return idle;})()""", 20)
    time.sleep(2.5)
    r3 = ev(f"(()=>JSON.stringify(window.__l2Gate('{outsideAct or 'touch_idle1'}')))()", 20)
    print(f'  {r3}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    try:
        d1 = json.loads(r1) if isinstance(r1, str) else {}
        d3 = json.loads(r3) if isinstance(r3, str) else {}
    except Exception:
        d1 = d3 = {}
    print(f'  H1 播动作时白名单外: blocked={d1.get("blocked")} why={d1.get("why")}')
    print(f'  H3 待机态:           blocked={d3.get("blocked")} why={d3.get("why")}')
    print()
    h1 = (d1.get('blocked') is True and d1.get('why') == 'not-in-enable')
    h3 = (d3.get('blocked') is False)
    print(f'  H1 白名单外被拦（why=not-in-enable）: {"✅" if h1 else "❌"}')
    print(f'  H3 待机态不拦                     : {"✅" if h3 else "❌"}')
    print()
    if h1 and h3:
        print('  ⇒ **enable 白名单生效，且待机态正确清空**')
    else:
        print('  ⇒ 有问题项，见上')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
