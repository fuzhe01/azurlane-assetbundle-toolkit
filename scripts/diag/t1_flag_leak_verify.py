#!/usr/bin/env python3
"""验证 `_flagOn` 的两个漏点是否真的导致「参数回默认」。

## 漏点（§259）
```
① 无 actionTrigger 的手写 STOGS 条目 → _flagOn 返回 false → 动作期间不写
② type=5 的 remove_com_list 判据依赖 mm.state.currentGroup，切换瞬间可能为空
   ⇒ 判成「在播」⇒ 误让路 ⇒ 不写
```

## 判据（commit 内采样，§239 手法）
对**每一类** STOGS 条目，在动作播放期间采样 commit，看该参数是否被写。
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
PREF = os.path.join(ROOT, '.diag', 'flagleak')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t1_flag_leak_verify'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10124)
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
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2

    mid = [0]

    def ev(expr, t=60):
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'_flagOn 漏点验证（{a.model}）')
    print('=' * 92)

    # 列出所有 STOGS 参数 + 它们的 actionTrigger.type
    v = ev("""(()=>{
      const L=(window.__l2StogsOf? window.__l2StogsOf('ougen_8') : null);
      return JSON.stringify(L ? L.map(t=>t.id+':'+t.trigger) : 'no-exit');
    })()""", 30)
    print(f'\n【STOGS 清单】{v}')

    print('\n【逐参数测试】')
    print('  参数 -> 动作播放期间 commit 里是否出现')

    params = ['ShoseOff', 'Stock1', 'Cloth1', 'BondEyes']
    for pn in params:
        ev(f"""(()=>{{
          window.__l2CommitWatch=new Set(['{pn}']);
          window.__l2CommitLast=null;
          return 1;
        }})()""", 20)
        ev(f"""(()=>{{
          try{{ window.__costumeToggle('{pn}'); }}catch(e){{}}
          return 1;
        }})()""", 20)
        time.sleep(1.0)
        base = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
        # 播动作
        ev("(()=>{ try{ window.__l2play('touch_drag1'); }catch(e){} return 1; })()", 25)
        seen = []
        for i in range(3):
            time.sleep(0.35)
            seen.append(ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25))
        print(f'  {pn:<12} 播动作前 {base}')
        for i, s in enumerate(seen):
            print(f'  {"":12} +{(i+1)*350}ms  {s}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 播动作期间 commit 里仍出现该参数 ⇒ _flagOn=true，正常
  · 播动作期间完全不出现     ⇒ _flagOn=false ⇒ 该参数在动作期间不写 ⇒ 回默认（**漏点**）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())
