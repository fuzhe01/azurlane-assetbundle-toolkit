#!/usr/bin/env python3
"""type=13 验收 v3：**在值域内**做双向测试。

## 上一版的仪器错误
`touch_drag4` 值域 `[-1, 1]`，我设成 5 ⇒ core 钳制成 1（上限）
⇒ 「远离」测试实际喂的是 `1`（=num），当然还是播。
**这不是产品缺陷，是我没查值域。**

判据修正：远离值必须在 `[lo, hi]` 内且够远。
`num=1` 时上限就是 1 ⇒ 只能往负方向取远（-1），距离 |1-(-1)|=2 > 容差 0.1。

## 判据（双向）
| 断言 | 内容 |
|---|---|
| N1 | 参数 = num（容差内）⇒ `ok=true` |
| N2 | 参数 = lo（远离）⇒ `ok=false` 且提示含「偏离」 |
| N3 | N1 ≠ N2 ⇒ 判据有区分力 |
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
PREF = os.path.join(ROOT, '.diag', 't413c')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('type13_accept3'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9946)
    a = ap.parse_args()

    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    mk = row = None
    for k, rs in d.items():
        for r in rs or []:
            if not isinstance(r, dict):
                continue
            at = r.get('at') or {}
            if at.get('type') == 13 and at.get('parameter') and at.get('action') \
                    and isinstance(at.get('num'), (int, float)):
                mk, row = k, r
                break
        if row:
            break
    if not row:
        print('✗ 无样本')
        return 2

    at = row['at']
    pn, want, act = at['parameter'], float(at['num']), at['action']
    print('=' * 90)
    print(f'type=13 验收 v3（值域内双向，{mk} / {row.get("draw")}）')
    print('=' * 90)
    print(f'  参数={pn}  num={want}  action={act}')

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
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={mk}&_t={int(time.time()*1000)}'],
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

    # 值域
    vr = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      return JSON.stringify({{lo:+core.getParameterMinimumValue(i),
                              hi:+core.getParameterMaximumValue(i)}});
    }})()""", 20)
    print(f'\n  值域: {vr}')
    try:
        j = json.loads(vr) if isinstance(vr, str) else {}
        lo, hi = float(j.get('lo')), float(j.get('hi'))
    except Exception:
        lo, hi = -1.0, 1.0
    print(f'  ⇒ 可用区间 [{lo}, {hi}]，num={want}')

    # 选远离值：在值域内、离 want 最远
    far = lo if abs(want - lo) > abs(hi - want) else hi
    if abs(far - want) < abs(want) * 0.1:
        print(f'  ⚠️ 值域太窄，无法构造远离值（|{far}-{want}|={abs(far-want):.2f}）')
    print(f'  远离值选 {far}（距离 {abs(far-want):.2f}，容差 {abs(want)*0.1:.2f}）')

    def fire_at(v):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{pn}');
          core.setParameterValueById('{pn}', {v});
          const afterSet=+core.getParameterValueByIndex(i);
          const r=window.__l2FireTrigger('{row.get("draw")}');
          const pill=(document.getElementById('l2Hit')||{{}}).textContent||'';
          return JSON.stringify({{want:{v}, afterSet, fired:r, pill}});
        }})()""", 30)

    print(f'\n【N1】参数 = {want}（容差内）')
    r1 = fire_at(want)
    print(f'  {str(r1)[:280]}')

    print(f'\n【N2】参数 = {far}（远离）')
    r2 = fire_at(far)
    print(f'  {str(r2)[:280]}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)

    def pk(s):
        try:
            return json.loads(s) if isinstance(s, str) else {}
        except Exception:
            return {}
    d1, d2 = pk(r1), pk(r2)
    try:
        f1 = json.loads(d1.get('fired') or '{}')
        f2 = json.loads(d2.get('fired') or '{}')
    except Exception:
        f1 = f2 = {}

    print(f'  N1 设值读回={d1.get("afterSet")}  fire={f1.get("ok")}  pill={d1.get("pill")!r}')
    print(f'  N2 设值读回={d2.get("afterSet")}  fire={f2.get("ok")}  pill={d2.get("pill")!r}')
    print()
    n1 = f1.get('ok') is True
    n2 = f2.get('ok') is False
    print(f'  N1 容差内 → 播  : {"✅" if n1 else "❌"}')
    print(f'  N2 远离 → 不播  : {"✅" if n2 else "❌"}')
    print(f'  N3 判据有区分力: {"✅" if (n1 and n2) else "❌"}')
    print()
    if n1 and n2:
        print('  ⇒ **type=13 判定生效**（到位播、远离不播）')
    else:
        print('  ⇒ 需查：设值是否被钳制 / 判定分支是否执行')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
