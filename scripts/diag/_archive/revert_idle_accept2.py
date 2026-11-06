#!/usr/bin/env python3
"""revert_idle_index 验收 v2：**必须走产品入口 `__l2play`**。

## 我上一版的错误（第四次同类）
用 `mm.startMotion('idle')` 直接播 —— 绕过了页面的 `play(g)`，
而 `revert_idle_index` 的复位逻辑写在 `play()` 的 `idleSet.has(g)` 分支里
⇒ 从未执行 ⇒ 探针 `__l2RevertIdleDbg` 恒 `null`。

**证据**：探针 null 而参数确实变了（0.19）—— 那个变化是「动作曲线/其它子系统」造成的，
不是我的复位。

## 三条断言
| # | 断言 |
|---|---|
| J1 | 走 `__l2play` 切待机 ⇒ 探针有值 且 参数被复位到 0 |
| J2 | 未声明的参数（`revert=-1`）⇒ **保持**不变 |
| J3 | 探针 `applied > 0` ⇒ 证明是本实现在起作用（不是别人） |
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
PREF = os.path.join(ROOT, '.diag', 'ria2')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='chuyue_2')
    ap.add_argument('--port', type=int, default=9926)
    a = ap.parse_args()

    d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                       encoding='utf-8'))
    rows = [r for r in (d.get(a.model) or []) if isinstance(r, dict)]
    hits = [r for r in rows if r.get('revert_idle_index') is not None
            and r.get('param') and r.get('param') != 'empty']
    ctrls = [r for r in rows if r.get('revert_idle_index') is None
             and r.get('revert') == -1 and r.get('param') and r.get('param') != 'empty']

    print('=' * 92)
    print(f'revert_idle_index 验收 v2（走 __l2play，{a.model}）')
    print('=' * 92)
    print(f'\n有 revert_idle_index 的 {len(hits)} 个:')
    for r in hits[:4]:
        print(f'  param={r.get("param"):<22} revert_idle={r.get("revert_idle_index")}')
    if not hits:
        print('✗ 该模型没有可测条目')
        return 2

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

    print(f'\n__l2play 可用: {ev("(()=>typeof window.__l2play)()", 20)}')

    pn = hits[0]['param']
    ctrl = ctrls[0]['param'] if ctrls else None

    def readp(p):
        return ev(f"""(()=>{{
          const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
          const i=core.getParameterIndex('{p}');
          return i<0? null : +core.getParameterValueByIndex(i);
        }})()""", 20)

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

    # 先播一个动作，再走 __l2play 切待机
    print(f'\n【准备】先播 touch_idle1（走 __l2play），把状态搞脏')
    print(f'  {play("touch_idle1")}')
    time.sleep(2.5)

    print(f'\n【J1】把 {pn} 设为非 0，再用 __l2play 切 idle')
    vv = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const core=m.internalModel.coreModel;
      const i=core.getParameterIndex('{pn}');
      const lo=i>=0?+core.getParameterMinimumValue(i):0;
      const hi=i>=0?+core.getParameterMaximumValue(i):1;
      return JSON.stringify({{lo,hi}});
    }})()""", 20)
    print(f'  值域: {vv}')
    try:
        j = json.loads(vv) if isinstance(vv, str) else {}
        lo, hi = j.get('lo') or 0, j.get('hi') or 1
    except Exception:
        lo, hi = 0, 1
    midv = lo + (hi - lo) * 0.6
    print(f'  设为 {midv:.3f}: {setp(pn, midv)}')
    print(f'  切前读数: {readp(pn)}')

    print(f'  → __l2play("idle")')
    print(f'    {play("idle")}')
    time.sleep(2.5)
    after1 = readp(pn)
    dbg = ev("(()=>JSON.stringify(window.__l2RevertIdleDbg?window.__l2RevertIdleDbg():null))()", 20)
    print(f'  切后 {pn} = {after1}')
    print(f'  探针 = {dbg}')

    if ctrl:
        print(f'\n【J2】对照 {ctrl}（revert=-1，无 revert_idle_index）设为非 0')
        print(f'  设为 0.5: {setp(ctrl, 0.5)}')
        print(f'  → __l2play("idle1")')
        print(f'    {play("idle1")}')
        time.sleep(2.5)
        after2 = readp(ctrl)
        print(f'  切后 {ctrl} = {after2}')
    else:
        after2 = None

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    try:
        dd = json.loads(dbg) if isinstance(dbg, str) else None
    except Exception:
        dd = None
    j3 = dd is not None and dd.get('applied', 0) > 0
    try:
        a1 = float(after1) if after1 is not None else None
    except Exception:
        a1 = None
    j1 = (a1 is not None and abs(a1) < 0.01)
    try:
        a2 = float(after2) if after2 is not None else None
        j2 = (a2 is not None and abs(a2 - 0.5) < 0.05)
    except Exception:
        j2 = None

    print(f'  探针 applied>0（本实现在起效）: {dd}  {"✅" if j3 else "❌"}')
    print(f'  J1 声明过的参数复位到 0     : {after1}  {"✅" if j1 else "❌"}')
    print(f'  J2 未声明的参数保持          : {after2}  {"✅" if j2 else ("⚠️ 无对照" if j2 is None else "❌")}')
    print()
    if j3 and j1:
        print('  ⇒ **revert_idle_index 生效（探针证明是本实现，非其它子系统）**')
    elif j1 and not j3:
        print('  ⇒ 参数被复位但探针无值 ⇒ 是别的机制在复位，本实现没跑')
    else:
        print('  ⇒ 未生效，需查 play() 分支')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
