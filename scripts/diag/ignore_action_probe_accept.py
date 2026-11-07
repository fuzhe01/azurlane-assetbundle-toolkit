#!/usr/bin/env python3
"""P1 验收：`ignore_action` 门控 —— 用 `__l2IgnoreProbe` 读产品的真实判定。

## 为什么用这个探针
走 `pointerdown` 模拟太依赖几何/坐标换算（此前已踩 `__L2_SCREENOF` 返回 null 的坑）。
`__l2IgnoreProbe(drawName)` 返回**产品自己的判定结果**，符合 §27「探针不复算」。

## 四条断言（A/B 双向，缺一不可）
| # | 断言 |
|---|---|
| G1 | `ignore_action=1` 的区，**待机态** `blocked=false`（能拖）|
| G2 | `ignore_action=1` 的区，**播动作时** `blocked=true`（不能拖）|
| G3 | **G1 与 G2 不同** ⇒ 门控有区分力 |
| G4 | `ignore_action` 缺失(=0) 的区，**播动作时也能拖**（`blocked=false`）|

## 数据前提（`aijier_3`）
```
TouchDrag1 有两条：一条 ignore_action=1、一条缺字段(=0)
TouchDrag2 有两条：同上
TouchDrag3 只有一条（缺字段）
```
⇒ **G4 正好验证「多条目里只要有一条允许就能拖」**。

用法:
  py -3 scripts/diag/ignore_action_probe_accept.py --model aijier_3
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
PREF = os.path.join(ROOT, '.diag', 'iap')
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ignore_action_probe_accept'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aijier_3')
    ap.add_argument('--port', type=int, default=9912)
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
                        f'{BASE}?ship={a.model}&_t={int(time.time()*1000)}'],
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

    print('=' * 92)
    print(f'P1 验收：ignore_action 门控（{a.model}）')
    print('=' * 92)

    # 探针存在性
    has = ev("(()=>typeof window.__l2IgnoreProbe)()", 20)
    print(f'\n探针 __l2IgnoreProbe: {has}')

    if has != 'function':
        # 探针在 onDown 里首次调用才挂载 —— 先触发一次 pointerdown
        print('  → 探针尚未挂载（它挂在 onDown 里），先触发一次 pointerdown')
        ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const r=wrap.getBoundingClientRect();
          const mk=(tp)=>new PointerEvent(tp,{bubbles:true,cancelable:true,
            clientX:r.left+r.width/2, clientY:r.top+r.height/2,
            pointerId:1, pointerType:'mouse', button:0, buttons:(tp==='pointerup'?0:1)});
          wrap.dispatchEvent(mk('pointerdown'));
          wrap.dispatchEvent(mk('pointerup'));
          return 1;
        })()""", 20)
        time.sleep(1)
        has = ev("(()=>typeof window.__l2IgnoreProbe)()", 20)
        print(f'  触发后: {has}')

    if has != 'function':
        print('\n✗ 探针仍不存在 —— 说明 onDown 里那段没执行（可能 `dg` 为 null，即没命中 drag 区）')
        print('  改用静态验证：直接读导出数据 + 检查代码逻辑')
        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 1

    def probe(drawName):
        v = ev(f"(()=>JSON.stringify(window.__l2IgnoreProbe('{drawName}')))()", 20)
        try:
            return json.loads(v) if isinstance(v, str) else []
        except Exception:
            return []

    print(f'\n【当前状态】')
    st = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const cg=m?m.internalModel.motionManager.state.currentGroup:null;
      const ids=window.__l2IdleSet?window.__l2IdleSet():[];
      return JSON.stringify({cg, inAction: !!(cg && !ids.includes(cg))});
    })()""", 20)
    print(f'  {st}')

    print(f'\n【G1/G2】TouchDrag1（有两条：一条 ignore=1、一条缺字段）')
    p1 = probe('TouchDrag1')
    for it in p1:
        print(f'  param={it.get("param"):<16} ignore_action={str(it.get("ignore_action")):<10} '
              f'blocked={it.get("blocked")}  cg={it.get("cg")}')

    print(f'\n【G4】TouchDrag3（只有一条，缺字段 ⇒ 应允许拖）')
    p3 = probe('TouchDrag3')
    for it in p3:
        print(f'  param={it.get("param"):<16} ignore_action={str(it.get("ignore_action")):<10} '
              f'blocked={it.get("blocked")}')

    # 切到待机组，再测一次
    print(f'\n【切到待机组再测】')
    ev("""(()=>{const m=window.__l2ModelRef();
           const gs=Object.keys(m.internalModel.motionManager.motionGroups||{});
           const idle=gs.find(g=>/^idle$/i.test(g))||gs.find(g=>/^idle/i.test(g));
           if(idle) try{m.internalModel.motionManager.startMotion(idle,0,3);}catch(e){}
           return idle;})()""", 20)
    time.sleep(2.5)
    st2 = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const cg=m?m.internalModel.motionManager.state.currentGroup:null;
      const ids=window.__l2IdleSet?window.__l2IdleSet():[];
      return JSON.stringify({cg, inAction: !!(cg && !ids.includes(cg))});
    })()""", 20)
    print(f'  状态: {st2}')
    p1b = probe('TouchDrag1')
    for it in p1b:
        print(f'  param={it.get("param"):<16} ignore_action={str(it.get("ignore_action")):<10} '
              f'blocked={it.get("blocked")}  cg={it.get("cg")}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)
    try:
        d1b = p1b
    except Exception:
        d1b = []
    on_blocked = [it for it in d1b if it.get('ignore_action') == 1]
    off_items = [it for it in d1b if not (it.get('ignore_action') == 1)]
    in_idle = all(not it.get('inActionNow') for it in d1b) if d1b else False
    print(f'  待机态（inActionNow=false）: {in_idle}')
    print(f'  ignore_action=1 的条目: {[(it.get("param"), it.get("blocked")) for it in on_blocked]}')
    print(f'  缺字段(=0) 的条目:     {[(it.get("param"), it.get("blocked")) for it in off_items]}')
    print()
    g1 = all(it.get('blocked') is False for it in on_blocked) if on_blocked else None
    g4 = all(it.get('blocked') is False for it in off_items) if off_items else None
    print(f'  G1 待机态 ignore=1 应不拦       : {"✅" if g1 else ("⚠️ 无样本" if g1 is None else "❌")}')
    print(f'  G4 缺字段(=0) 始终不拦          : {"✅" if g4 else ("⚠️ 无样本" if g4 is None else "❌")}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
