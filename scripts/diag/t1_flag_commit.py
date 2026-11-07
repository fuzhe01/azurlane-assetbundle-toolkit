#!/usr/bin/env python3
"""用 `commit` 内采样验证 `_parameterUpdateFlag`（避开 loadParameters 复原假象）。"""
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
PREF = os.path.join(ROOT, '.diag', 'flag2')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t1_flag_commit'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ShoseOff')
    ap.add_argument('--port', type=int, default=10102)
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    pn = a.param
    print('=' * 88)
    print(f'_parameterUpdateFlag 验证（commit 内采样，{a.model} / {pn}）')
    print('=' * 88)

    ev(f"""(()=>{{
      window.__l2CommitWatch=new Set(['{pn}']);
      window.__l2CommitLast=null;
      return 1;
    }})()""", 20)
    print(f'  已注册监视 {pn}')

    def dump(tag):
        r = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
        print(f'  [{tag}] commitLast = {r}')

    print(f'\n【① 设参数为 1（用 costumeToggle 走 P_COSTUME=40）】')
    ev(f"""(()=>{{ try{{ window.__costumeToggle('{pn}'); }}catch(e){{}} return 1; }})()""", 25)
    time.sleep(1.2)
    dump('after toggle')

    print(f'\n【② 播 type=2 动作 touch_drag1，看 commit 里参数是否**仍在写**】')
    ev("(()=>{ window.__l2CommitLast=null; try{ window.__l2play('touch_drag1'); }catch(e){} return 1; })()", 25)
    for i in range(5):
        time.sleep(0.4)
        dump(f'playing+{(i+1)*400}ms')

    print(f'\n【③ 播完】')
    time.sleep(1.5)
    dump('after finish')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('  · commit 里参数持续出现（值稳定在玩家值）⇒ `_parameterUpdateFlag` 生效')
    print('  · commit 里参数完全不出现 ⇒ flag=false（让路给动作曲线）')
    print('  · commit 里参数被写成 0 ⇒ 动作曲线覆盖了')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
