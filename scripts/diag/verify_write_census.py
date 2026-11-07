#!/usr/bin/env python3
"""验收 §317 写者记账钩子 —— 阶段 2 的数据基础。

## 判据
```
① 钩子必须真的拦到写：`__l2WriteCensusRead()` 里 total > 0
② 清单里必须出现 **paramExec.commit** 的调用点（唯一合法入口）
③ 总计数与 `__l2CommitTotal` 同量级（差太多 = 漏拦）
④ 阴性：不带 `?census=1` 时钩子**不装**（__l2WriteCensus 应为 undefined）
   ⇒ 证明它真的只在诊断模式生效、不影响正常性能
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
PREF = os.path.join(ROOT, '.diag', 'census')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def run_case(url_suffix, port, tag):
    """起一次浏览器，返回页面读取结果。"""
    import chrome_tree
    import websocket
    import paths as P

    pref = os.path.join(PREF, tag)
    os.makedirs(pref, exist_ok=True)
    pe = pref.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship=ougen_8{url_suffix}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return None, None, kill

    mid = [0]

    def ev(expr, t=120):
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
    time.sleep(4.0)
    return ev, ws, kill


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_write_census'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    a_ = Assert('write-census')
    print('=' * 96)
    print('验收 §317 写者记账钩子')
    print('=' * 96)

    # ── 正测：带 census=1 ──
    print('\n【① 正测：?census=1】')
    ev, ws, kill = run_case('&census=1', 10560, 'on')
    if ev is None:
        print('✗ 连不上')
        return 2

    # 播几个动作制造写入
    for g in ('idle', 'touch_drag3', 'idle9'):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(1.6)

    r = ev("(()=>{ try{ return JSON.stringify(window.__l2WriteCensusRead?window.__l2WriteCensusRead():null); }"
           "catch(e){ return 'ERR:'+e; } })()", 30)
    print(f'  {str(r)[:600]}')
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    total = d.get('total') or 0
    a_.check('钩子必须真的拦到写（total > 0）', {'total': total}, ok=(total > 0))

    callers = d.get('topCallers') or []
    has_commit = any('commit' in str(c[0]).lower() or 'paramExec' in str(c[0]) for c in callers)
    print(f'\n  调用者 top:')
    for c in callers[:12]:
        print(f'    {c[1]:>6}  {str(c[0])[:110]}')
    a_.check('清单里必须出现 paramExec.commit 的调用点（唯一合法入口）',
             {'found': has_commit, 'n': len(callers)}, ok=has_commit)

    # ③ 与 commitTotal 同量级
    ct = ev("(()=>{ try{ return +(window.__l2CommitTotal||0); }catch(e){ return -1; } })()", 20)
    print(f'\n  __l2WriteCensus.total={total}   __l2CommitTotal={ct}')
    if isinstance(ct, (int, float)) and ct > 0:
        ratio = total / ct
        print(f'  比值 = {ratio:.2f}')
        a_.check('总计数应与 __l2CommitTotal 同量级（0.3 ~ 20 倍）',
                 {'total': total, 'commit': ct, 'ratio': round(ratio, 2)},
                 ok=(0.3 <= ratio <= 20))

    if ws:
        ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ── 阴性：不带 census ──
    print('\n【④ 阴性：不带 ?census=1 ⇒ 钩子不应装】')
    ev2, ws2, kill2 = run_case('', 10562, 'off')
    if ev2 is not None:
        r2 = ev2("(()=>{ try{ return JSON.stringify({"
                 "hasCensus: typeof window.__l2WriteCensus,"
                 "hasRead: typeof window.__l2WriteCensusRead}); }catch(e){ return 'ERR'; } })()", 25)
        print(f'  {r2}')
        a_.check('未启用时 __l2WriteCensus 必须是 undefined（零开销）',
                 r2, ok=('undefined' in str(r2)))
        if ws2:
            ws2.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill2],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())