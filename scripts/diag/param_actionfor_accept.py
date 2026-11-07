#!/usr/bin/env python3
"""参数敏感机制终极验收 v3：直接读 `__l2ActionFor` / `__l2ActionCands`。

## 判据（三条必须不同）
`baifeng_2` / `TouchDrag13` 真源两条：
```
num=[5,10) → touch_idle8
num=[0,5)  → touch_drag9
```
| 参数值 | 期望 `__l2ActionFor` 返回 |
|---|---|
| 7  （∈[5,10)） | `action=touch_idle8` |
| 2  （∈[0,5)）  | `action=touch_drag9` |
| 15 （都不匹配）| **`null`** |

## 先验 `__l2ActionCands` 返回 2 条 —— 这是「ACTION_MAP 存了数组」的证据。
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
PREF = os.path.join(ROOT, '.diag', 'paf3')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('param_actionfor_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='baifeng_2')
    ap.add_argument('--draw', default='TouchDrag13')
    ap.add_argument('--param', default='touch_drag13')
    ap.add_argument('--port', type=int, default=9898)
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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    print('=' * 92)
    print(f'参数敏感终极验收 v3（{a.model} / {a.draw} / 参数 {a.param}）')
    print('=' * 92)

    print(f'\n【V1】探针可用性')
    v = ev("(()=>JSON.stringify({af:typeof window.__l2ActionFor, ac:typeof window.__l2ActionCands}))()", 20)
    print(f'  {v}')

    print(f'\n【V2】__l2ActionCands（该 draw 的**全部**候选）')
    v2 = ev(f"(()=>JSON.stringify(window.__l2ActionCands('{a.draw}')))()", 20)
    print(f'  {v2}')
    try:
        cands = json.loads(v2) if isinstance(v2, str) else []
    except Exception:
        cands = []
    print(f'  ⇒ 候选 {len(cands)} 条 {"✅ 数组生效" if len(cands) > 1 else "⚠️ 只有 1 条（覆盖未修或该 draw 真源只 1 条）"}')

    def probe(setval):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{a.param}');
          if(i<0) return JSON.stringify({{err:'param not found: {a.param}'}});
          core.setParameterValueById('{a.param}', {setval});
          core.update();
          const cur=+core.getParameterValueByIndex(i);
          const r=window.__l2ActionFor('{a.draw}');
          return JSON.stringify({{cur, setTo:{setval}, picked:r}});
        }})()""", 30)

    print(f'\n【V3】区间选择（三条必须不同）')
    r7 = probe(7)
    print(f'  参数=7  (∈[5,10)): {r7}')
    r2 = probe(2)
    print(f'  参数=2  (∈[0,5)) : {r2}')
    r15 = probe(15)
    print(f'  参数=15 (不匹配)  : {r15}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)

    def pk(r):
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        return d
    d7, d2, d15 = pk(r7), pk(r2), pk(r15)
    p7 = (d7.get('picked') or {}).get('action')
    p2 = (d2.get('picked') or {}).get('action')
    p15 = d15.get('picked')

    print(f'  参数 7  → {p7}')
    print(f'  参数 2  → {p2}')
    print(f'  参数 15 → {p15}')
    print()
    ok_a = (p7 is not None and p2 is not None and p7 != p2)
    ok_b = (p15 is None)
    print(f'  7 vs 2 返回**不同动作**: {"✅" if ok_a else "❌"}')
    print(f'  15 返回 null（不播）    : {"✅" if ok_b else "❌"}')
    print()
    if ok_a and ok_b:
        print('  ⇒ **参数敏感机制完整生效**：')
        print('     同一区在不同参数值下 ⇒ 返回不同动作 / 或不返回（不播）')
        print('     这正是「输入参数不同 ⇒ 播有差异的动画」的实现')
    elif ok_a:
        print('  ⇒ 区间分支生效，但「不匹配⇒null」没生效（可能 fallback 到了某条）')
    else:
        print('  ⇒ 未生效，需查 actionFor 的 core 读取路径')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
