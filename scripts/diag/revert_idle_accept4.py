#!/usr/bin/env python3
"""revert_idle_index 验收 v4：在 `commit` **写入瞬间**采样。

## 为什么前三次都不对
| 版本 | 采样点 | 为什么错 |
|---|---|---|
| v1 | `play()` 里 `paramExec.put` 之后 | put 只**入队**，还没写 |
| v2 | 走 `__l2play` 后外部读 core | 帧末 `loadParameters()` 复原快照 |
| v3 | `stateApply` 的 `commit` 之后 | `_rvPending` 已消费，`applied` 是上次的值 ⇒ 跨帧错位 |

## v4 的判据
在 `commit` 内部 `setParameterValueById` 之后立刻采样（`__l2CommitLast`）。
这是唯一「写出什么就读到什么」的位置。

## 断言
| # | 断言 |
|---|---|
| L1 | `applied > 0`（复位入队成功）|
| L2 | `__l2CommitLast[param] === 0`（**写入瞬间**读回 0）|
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
PREF = os.path.join(ROOT, '.diag', 'ria4')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('revert_idle_accept4'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='shengluyisi_5')
    ap.add_argument('--port', type=int, default=9938)
    a = ap.parse_args()

    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    rows = [r for r in (d.get(a.model) or []) if isinstance(r, dict)]
    hits = [r for r in rows if r.get('revert_idle_index') is not None
            and r.get('param') and r.get('param') != 'empty']
    if not hits:
        print('✗ 该模型无可测条目')
        return 2

    print('=' * 90)
    print(f'revert_idle_index 验收 v4（commit 写入瞬间采样，{a.model}）')
    print('=' * 90)
    print(f'\n声明过的条目 {len(hits)} 个:')
    for r in hits[:5]:
        print(f'  param={r.get("param"):<24} revert_idle={r.get("revert_idle_index")!r}')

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

    pn = hits[0]['param']

    # 注册监视集合
    ev(f"""(()=>{{ window.__l2CommitWatch=new Set({json.dumps([r['param'] for r in hits])}); return 1; }})()""", 20)
    print(f'\n已注册监视集合（{len(hits)} 个参数）')

    def setp(p, v):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{p}');
          if(i<0) return JSON.stringify({{err:'no param'}});
          core.setParameterValueById('{p}', {v}); core.update();
          return JSON.stringify({{now:+core.getParameterValueByIndex(i)}});
        }})()""", 20)

    def play(g):
        return ev(f"(()=>{{ try{{ return JSON.stringify({{ok:window.__l2play('{g}')}}); }}"
                  f"catch(e){{ return JSON.stringify({{err:''+e}}); }} }})()", 30)

    print(f'\n【准备】播 touch_idle1，把 {pn} 设为 18')
    print(f'  {play("touch_idle1")}')
    time.sleep(2)
    print(f'  设定: {setp(pn, 18)}')
    time.sleep(0.5)

    # 清空 last
    ev("(()=>{ window.__l2CommitLast=null; return 1; })()", 20)

    print(f'\n【L1/L2】__l2play("idle") → 读 commit 写入瞬间')
    print(f'  {play("idle")}')
    time.sleep(2.5)

    dbg = ev("(()=>JSON.stringify(window.__l2RevertIdleDbg?window.__l2RevertIdleDbg():null))()", 20)
    last = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 20)
    print(f'  __l2RevertIdleDbg = {dbg}')
    print(f'  __l2CommitLast    = {str(last)[:400]}')

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    try:
        dd = json.loads(dbg) if isinstance(dbg, str) else {}
    except Exception:
        dd = {}
    try:
        ll = json.loads(last) if isinstance(last, str) else {}
    except Exception:
        ll = {}

    l1 = dd.get('applied', 0) > 0
    l2 = (pn in ll) and abs(float(ll.get(pn, 999))) < 0.01
    print(f'  L1 applied>0                 : {dd.get("applied")}  {"✅" if l1 else "❌"}')
    print(f'  L2 commit 写入瞬间 {pn}=0 : {ll.get(pn)}  {"✅" if l2 else "❌"}')
    print()
    if l1 and l2:
        print('  ⇒ **revert_idle_index 生效**：commit 把参数写成 0，读回也是 0')
        print('     （帧末 loadParameters 复原快照 ⇒ 外部读数非 0 是运行时正常行为）')
    elif l1:
        print(f'  ⇒ 入队成功但写入瞬间读到 {ll.get(pn)} ⇒ 被更高优先级覆盖')
        print(f'     写入的全部: {list(ll.items())[:8]}')
    else:
        print('  ⇒ 未入队，查 _rvPending 流转')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
