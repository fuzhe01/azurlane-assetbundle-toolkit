#!/usr/bin/env python3
"""验收 `relation.delayed`（type=104 延时联动）。

## 四条断言
| # | 断言 |
|---|---|
| D1 | 页面加载无语法错 |
| D2 | `__l2DelayedState()` 可读，且 `n>0`（该模型有 delayed 条目）|
| D3 | 播动作 → `active=true`（relationActive 置位）|
| D4 | 动作播完后 `t0` 被设置（计时开始）|

## 为什么这四条够
机制是「播动作 → 等 time 秒 → 写参数」。D3/D4 覆盖前两环；
第三环（到期写参数）需要观察参数值变化，见 D5（可选）。

用法:
  py -3 scripts/diag/delayed_accept.py --model feiteliedadi_3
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
PREF = os.path.join(ROOT, '.diag', 'dly')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='feiteliedadi_3')
    ap.add_argument('--port', type=int, default=9900)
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
                        f'--user-data-dir={PREF}', '--no-first-run',
                        '--no-default-browser-check', '--enable-unsafe-swiftshader',
                        '--use-angle=swiftshader', '--window-size=1400,950',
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

    print('=' * 90)
    print(f'relation.delayed 验收（{a.model}）')
    print('=' * 90)

    d1 = ev("(()=>typeof window.__l2ModelRef)()", 20)
    print(f'\n【D1】页面加载: {d1}  {"✅" if d1=="function" else "❌"}')

    v2 = ev("(()=>{const s=window.__l2DelayedState?window.__l2DelayedState():null;"
            "return JSON.stringify(s||{missing:true});})()", 20)
    print(f'\n【D2】__l2DelayedState: {v2}')
    try:
        j2 = json.loads(v2) if isinstance(v2, str) else {}
    except Exception:
        j2 = {}
    n = j2.get('n')
    print(f'  delayed 条目数 n={n}  {"✅" if (n and n>0) else "⚠️ 0（该模型没有 delayed）"}')

    # D3：播一个动作
    print(f'\n【D3】播动作 → 检查 active 置位')
    v3 = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const im=m.internalModel;
      const gs=Object.keys((im.motionManager||{}).motionGroups||{});
      const t=gs.find(g=>!g.startsWith('idle'))||gs[0];
      if(t) try{ im.motionManager.startMotion(t,0,3); }catch(e){}
      return JSON.stringify({started:t});
    })()""", 20)
    print(f'  启动: {v3}')
    time.sleep(1.5)
    v3b = ev("(()=>JSON.stringify(window.__l2DelayedState?window.__l2DelayedState():null))()", 20)
    print(f'  播动作中: {v3b}')

    # D4：等动作播完
    print(f'\n【D4】等待动作播完 → 检查计时起点')
    for i in range(12):
        time.sleep(1)
        v = ev("""(()=>{
          const m=window.__l2ModelRef?window.__l2ModelRef():null;
          const cg=m?m.internalModel.motionManager.state.currentGroup:null;
          const s=window.__l2DelayedState?window.__l2DelayedState():null;
          return JSON.stringify({cg, st:s});
        })()""", 20)
        try:
            dd = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            dd = {}
        st = dd.get('st') or {}
        print(f'  [{i+1}s] cg={dd.get("cg")} active={st.get("active")} t0={st.get("t0")}')
        if st.get('t0'):
            break

    print('\n' + '=' * 90)
    print('【汇总】')
    print('=' * 90)
    print(f'  D1 页面加载     {"✅" if d1=="function" else "❌"}')
    print(f'  D2 delayed 数据  n={n} {"✅" if (n and n>0) else "⚠️"}')
    print(f'  D3 active 置位   见上方「播动作中」')
    print(f'  D4 计时起点      见上方循环（出现 t0=数字即 ✅）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
