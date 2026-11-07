#!/usr/bin/env python3
"""验证范围夹紧是否真的生效（并检查 core.getParameterIndex 是否存在）。"""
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
PREF = os.path.join(ROOT, '.diag', 'clampv')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('clamp_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9884)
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
                    return '__EXC'
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 90)
    print(f'范围夹紧验收（{a.model}）')
    print('=' * 90)

    # V1: API 存在性
    v = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m&&m.internalModel?m.internalModel.coreModel:null;
      if(!core) return JSON.stringify({err:'no core'});
      return JSON.stringify({
        hasGetParameterIndex: typeof core.getParameterIndex === 'function',
        hasMin: typeof core.getParameterMinimumValue === 'function',
        hasMax: typeof core.getParameterMaximumValue === 'function',
        hasGetById: typeof core.getParameterValueById === 'function',
        hasSetById: typeof core.setParameterValueById === 'function',
      });
    })()""", 20)
    print(f'\n【V1】core API 存在性: {v}')
    try:
        d1 = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        d1 = {}
    ok1 = d1.get('hasGetParameterIndex') and d1.get('hasMin') and d1.get('hasMax')
    print(f'  ⇒ {"✅ 全部存在" if ok1 else "❌ 缺 API（夹紧会静默失效）"}')

    # V2: 夹紧实测 —— 故意写越界值
    print(f'\n【V2】夹紧实测：故意写越界值，看是否被拉回值域')
    v2 = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const core=m.internalModel.coreModel;
      const ids=core._parameterIds||[];
      // 找第一个有意义的参数
      let pid=null, ix=-1;
      for(let i=0;i<ids.length;i++){
        const nm=String(ids[i]);
        if(/^Param/i.test(nm)){ pid=nm; ix=i; break; }
      }
      if(!pid) return JSON.stringify({err:'no param'});
      const lo=+core.getParameterMinimumValue(ix), hi=+core.getParameterMaximumValue(ix);
      const before=+core.getParameterValueById(pid);
      // 写一个远超上界的值
      core.setParameterValueById(pid, hi+100);
      const afterHigh=+core.getParameterValueById(pid);
      // 写一个远低于下界的值
      core.setParameterValueById(pid, lo-100);
      const afterLow=+core.getParameterValueById(pid);
      // 还原
      core.setParameterValueById(pid, before);
      return JSON.stringify({pid, lo, hi, before, afterHigh, afterLow});
    })()""", 20)
    print(f'  {v2}')
    try:
        d2 = json.loads(v2) if isinstance(v2, str) else {}
    except Exception:
        d2 = {}
    if d2.get('pid'):
        print(f'  参数 {d2["pid"]} 值域 [{d2["lo"]:.2f}, {d2["hi"]:.2f}]')
        print(f'    写 hi+100 后 = {d2["afterHigh"]:.2f}  '
              f'{"✅ 已夹紧" if abs(d2["afterHigh"]-d2["hi"])<0.01 else "⚠️ 未夹紧（core 自己不管）"}')
        print(f'    写 lo-100 后 = {d2["afterLow"]:.2f}  '
              f'{"✅ 已夹紧" if abs(d2["afterLow"]-d2["lo"])<0.01 else "⚠️ 未夹紧"}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
