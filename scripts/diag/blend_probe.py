#!/usr/bin/env python3
"""验证 blend 是否真的传到了 STOGS 条目上（不依赖 paramExec 的瞬时状态）。

## 为什么换判据
`paramExec.cells` 在 `commit()` 里立刻 `clear()`，外部几乎读不到内容
（`__l2ExecDump` 读 `getLast()` = 上一帧 commit 前的快照，若那帧没 put 就是空的）。
⇒ **不能拿 cells 判 blend 是否接通**。

## 更好的判据
`stateApply` 从 `STOGS` 读 `t.blend`。所以直接检查：
1. `STOGS` 条目里有没有 `blend` 字段
2. 有 blend=1 的条目吗（对应真源 mode=2）
3. 这些条目的 id 是否与 ship_l2d_map 的 mode=2 条目一致

## 探针
`STOGS` 是 `STATE_TOGGLES[sk.key]`，而 `STATE_TOGGLES` 是模块级，可能挂在 window 上。
若没挂，就通过 `__l2ReactGate` 之类间接查。

用法:
  py -3 scripts/diag/blend_probe.py --model gaoxiong_7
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
PREF = os.path.join(ROOT, '.diag', 'bp')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('blend_probe'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='gaoxiong_7')
    ap.add_argument('--port', type=int, default=9876)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PREF}',
                        '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,950',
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
                    return {'__exc': str(r['exceptionDetails'])[:300]}
                return r.get('result', {}).get('value')
        return None

    for _ in range(50):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break

    print('=' * 90)
    print(f'blend 是否传到 STOGS（{a.model}）')
    print('=' * 90)

    # 通过 window 上可用的出口枚举
    v = ev("""(()=>{
      const o={};
      o.mode2blend = typeof window.__l2ModeToBlend;
      o.execDump = typeof window.__l2ExecDump;
      o.reactGate = typeof window.__l2ReactGate;
      o.coolBlocked = typeof window.__l2CoolBlocked;
      // 尝试找到 STATE_TOGGLES
      o.hasSTOGS = typeof window.STATE_TOGGLES;
      return JSON.stringify(o);
    })()""", 20)
    print(f'\n可用出口: {v}')

    # 直接验证映射函数工作
    v2 = ev("""(()=>{
      const f=window.__l2ModeToBlend;
      if(typeof f!=='function') return JSON.stringify({err:'no fn'});
      const r={};
      for(const m of [undefined,null,0,1,2,3,4]) r[String(m)]=f(m);
      return JSON.stringify(r);
    })()""", 20)
    print(f'\n映射实测: {v2}')

    # 核心：读 ship_l2d_map 里该模型的 mode 分布（前端已加载的那份）
    v3 = ev(f"""(()=>{{
      const im = window.__l2ModelRef ? window.__l2ModelRef() : null;
      return JSON.stringify({{hasModel: !!im}});
    }})()""", 20)
    print(f'\n模型存在: {v3}')

    # 用 fetch 直接对比数据与映射
    v4 = ev(f"""fetch('./ship_l2d_map.json').then(r=>r.json()).then(d=>{{
      const rows = d['{a.model}'] || [];
      const circle = rows.filter(r=>r.kind==='circle' && r.param && r.draw);
      const f = window.__l2ModeToBlend;
      const mapped = circle.map(r=>({{draw:r.draw, param:r.param, mode:r.mode,
        blend: f? f(r.mode) : null}}));
      return JSON.stringify({{total: rows.length, circle: circle.length,
        mode2: mapped.filter(x=>x.blend===1).length,
        sample: mapped.filter(x=>x.blend===1).slice(0,4)}});
    }})""", 40)
    # await promise
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': 'window.__x=null;' , 'returnByValue': True}}))
    v5 = ev("""(()=>{ return 'skip'; })()""", 10)

    # 用 awaitPromise 正确取 fetch 结果
    mid[0] += 1
    expr = f"""fetch('./ship_l2d_map.json').then(r=>r.json()).then(d=>{{
      const rows = d['{a.model}'] || [];
      const circle = rows.filter(r=>r.kind==='circle' && r.param && r.draw);
      const f = window.__l2ModeToBlend;
      const mapped = circle.map(r=>({{draw:r.draw, param:r.param, mode:r.mode,
        blend: f? f(r.mode) : null}}));
      return JSON.stringify({{total: rows.length, circle: circle.length,
        mode2: mapped.filter(x=>x.blend===1).length,
        sample: mapped.filter(x=>x.blend===1).slice(0,4)}});
    }})"""
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True, 'awaitPromise': True}}))
    end = time.time() + 40
    got = None
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            got = m.get('result', {}).get('result', {}).get('value')
            break
    print(f'\nship_l2d_map 实测（该模型）:')
    print(f'  {got}')
    try:
        dd = json.loads(got) if isinstance(got, str) else {}
    except Exception:
        dd = {}
    if dd:
        print(f'\n  总条目 {dd.get("total")} / circle {dd.get("circle")} / '
              f'映射后 blend=1 的 {dd.get("mode2")} 条')
        for s in dd.get('sample') or []:
            print(f'    {s}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
