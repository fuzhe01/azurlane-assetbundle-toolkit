#!/usr/bin/env python3
"""全局验收：三种 `listener_data` 触发键是否都生效。

## 真源三类
```
type=1 ON_ACTION_PLAY        → 动作名   （42 行 / 18 模型）   ← 唇印 KissShow
type=2 ON_ACTION_DRAG_CLICK  → 区名     （11 行 /  5 模型）   ← 全新
type=3 ON_ACTION_CHANGE_IDLE → idle 号  （ 7 行 /  6 模型）   ← 全新
```
## 判据（cell 级，不靠像素）
1. **type=1**：`ougen_8` 播 `touch_idle12` ⇒ `KissShow=7`；播 `touch_idle24` ⇒ `0`
2. **type=3**：`zhangwu_2` 的 `touch_drag24` 有 `{'0': 0}` ⇒ 切到 `idle`（=idle0/1）时应设 0
   （选一个值非 0 的模型更好：`suweiaitongmeng_3` 有 `{'7':0,'10':0}`）
3. **type=2**：查一个 type=2 的行，逐字段列出，确认前端能查到（用 `_zoneStateFor` 逻辑复算）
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
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def offline():
    print('=' * 94)
    print('① 离线核对：三类 state_sets 的键形态')
    print('=' * 94)
    prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                          encoding='utf-8'))
    from collections import Counter
    kinds = Counter()
    samples = {'1': [], '2': [], '3': []}
    for m, rows in prod.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            if not isinstance(r, dict):
                continue
            ss = r.get('state_sets')
            if not ss:
                continue
            st = r.get('state_type')
            kinds[str(st)] += 1
            if st in (1, 2, 3) and len(samples[str(st)]) < 3:
                samples[str(st)].append((m, r.get('param'), ss))
    print(f'  state_type 分布: {dict(kinds)}')
    for t in ('1', '2', '3'):
        print(f'\n  type={t} 样例:')
        for m, p, ss in samples[t]:
            print(f'    {m:<24} param={str(p):<16} {json.dumps(ss, ensure_ascii=False)[:110]}')


def online(model, port, cases):
    import chrome_tree
    import websocket
    import paths as P

    PREF = os.path.join(ROOT, '.diag', 'globalk')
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
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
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
        return 1

    mid = [0]

    def ev(expr, t=90):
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

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print(f'\n{"=" * 94}')
    print(f'② 在线验收（{model}）')
    print('=' * 94)

    param = cases['param']
    watch = cases['watch']
    ev("(()=>{ window.__l2CommitWatch=new Set(%s); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(watch), 20)

    for pose in cases['poses']:
        ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(1.6)
        commit = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
        vals = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const o={};
          for(const k of %s){ const i=c.getParameterIndex(k);
            o[k]= i<0?null:+c.getParameterValueByIndex(i); }
          return JSON.stringify(o);
        })()""" % json.dumps(watch), 25)
        print(f'  {pose:<16} commit={str(commit)[:60]:<62} 外部={vals}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_listener_global'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    offline()

    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10178)
    a = ap.parse_args()

    # type=1 验收（已做过，这里复核）+ type=3 验收
    rc = online('ougen_8', a.port, {
        'param': 'KissShow',
        'watch': ['KissShow'],
        'poses': ['touch_idle12', 'touch_idle24', 'idle'],
    })
    if rc:
        return rc

    print('\n' + '=' * 94)
    print('③ type=3 模型的数据形态（zhangwu_2 / suweiaitongmeng_3）')
    print('=' * 94)
    prod = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                          encoding='utf-8'))
    for m in ('zhangwu_2', 'suweiaitongmeng_3', 'baifeng_2', 'xinzexi_5'):
        rows = [r for r in (prod.get(m) or []) if isinstance(r, dict)]
        hits = [(r.get('param'), r.get('state_sets')) for r in rows if r.get('state_type') == 3]
        print(f'  {m:<22} type=3 行: {hits}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · type=1：touch_idle12 → KissShow=7、touch_idle24 → 0
  · type=3：模型里 {'1':0} / {'7':0} 这类 ⇒ 前端 `_truthStateFor('idle1')` 应命中
  · type=2：`_zoneStateFor(区名)` 在点击时应用
  ⇒ 三类都生效才算「全局修复」''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
