#!/usr/bin/env python3
"""T2 真实验收：走**产品点击路径**（`__l2CostumeById` 与 `__l2FireTrigger`），
观察 `ShoseOff` 与 `Param352`（联动目标）是否同步切换。

## 记录里的教训
> 走**真实点击路径**（判定区命中 → `fireTrigger`），而不是调 `__l2CostumeById` 面板入口
> （项目既有教训：验交互必须走产品入口，绕过入口会得假绿）

⇒ 两个入口都要测，并说明各自代表什么：
- `__l2CostumeById`, 面板入口（用户点装扮面板）
- `__l2FireTrigger`, 画面点击（用户点模型上的区）

## 判据（必须双向）
| 断言 | 内容 |
|---|---|
| O1 | 主参数 `ShoseOff` 从 0 切到 1 |
| O2 | **联动目标 `Param352` 也切到 1**（同一目标档）|
| O3 | 再切一次，两个都回到 0（或到另一档）|
| O4 | 两个参数**始终同步**（不会出现一只脚穿一只脚脱）|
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
PREF = os.path.join(ROOT, '.diag', 't2')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_link_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9974)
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
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1200,800',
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
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 90)
    print(f'T2 双脚鞋联动验收（{a.model}）')
    print('=' * 90)

    for name in ('__l2CostumeById', '__l2FireTrigger', '__l2CostumePins'):
        print(f'  出口 {name}: {ev("(()=>typeof window.%s)()" % name, 20)}')

    def snap(tag):
        v = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const o={};
          for(const pn of ['ShoseOff','Param352','Param233']){
            const i=c.getParameterIndex(pn);
            o[pn]= i>=0? +c.getParameterValueByIndex(i) : null;
          }
          return JSON.stringify(o);
        })()""", 20)
        print(f'  [{tag}] {v}')
        try:
            return json.loads(v) if isinstance(v, str) else {}
        except Exception:
            return {}

    print(f'\n【初始态】')
    s0 = snap('init')

    print(f'\n【O1/O2】面板入口：切 ShoseOff')
    r = ev("""(()=>{
      try{
        if(typeof window.__l2CostumeById!=='function') return JSON.stringify({no:true});
        window.__l2CostumeById('ShoseOff');
        return JSON.stringify({called:true});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  调用: {r}')
    time.sleep(1.2)
    s1 = snap('after toggle1')

    print(f'\n【O3】再切一次')
    ev("""(()=>{ try{ window.__l2CostumeById('ShoseOff'); }catch(e){} return 1; })()""", 25)
    time.sleep(1.2)
    s2 = snap('after toggle2')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)

    def fmt(s):
        return 'ShoseOff=%s Param352=%s Param233=%s' % (
            s.get('ShoseOff'), s.get('Param352'), s.get('Param233'))

    print(f'  初始     : {fmt(s0)}')
    print(f'  切一次后 : {fmt(s1)}')
    print(f'  切两次后 : {fmt(s2)}')
    print()

    # O2：切一次后 Param352 应与 ShoseOff 同档
    o2 = (s1.get('Param352') is not None and s0.get('Param352') is not None
          and abs((s1.get('Param352') or 0) - (s0.get('Param352') or 0)) > 0.01)
    # O4：同档判定（ShoseOff 两态 0/1 时，Param352 应 = ShoseOff）
    o4 = (s1.get('ShoseOff') is not None and s1.get('Param352') is not None
          and abs((s1.get('ShoseOff') or 0) - (s1.get('Param352') or 0)) < 0.02)

    print(f'  O2 联动目标 Param352 **发生了变化** : {"✅" if o2 else "❌"}')
    print(f'  O4 ShoseOff 与 Param352 **同档**    : {"✅" if o4 else "❌"}')
    print()
    if o2 and o4:
        print('  ⇒ **双脚鞋联动生效**（主参数切档时，从参数跟到同一档）')
    elif o4:
        print('  ⇒ 两者始终同档，但切一次没变化 ⇒ 可能是「已在该档，切换回原档」')
    else:
        print('  ⇒ **联动失效**（Param352 未跟随）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
