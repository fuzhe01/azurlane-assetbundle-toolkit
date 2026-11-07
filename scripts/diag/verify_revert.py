#!/usr/bin/env python3
"""验收：`revert` 是**延迟毫秒**（目标恒为 `startValue`），不是目标数值。

## 真源（`live2ddrag.lua:282-288` + `:927-955`）
```
revert > 0  ⇒  parameterToStart = revert/1000 秒   （延迟多久开始回弹）
              到期 setTargetValue(**startValue**)   （目标恒为起始值）
```
## 判据（三步）
```
① 拖动 `aerbien_3/TouchDrag2`（revert=100, start_value=0, range=[0,10]）
   ⇒ 参数被推到中间某值（例如 5）
② 松手后 **100ms 内**：值应**保持**在 5（还在延迟窗口里，没有立刻回弹）
③ 松手后 **~300ms**：值应回到 **0**（startValue），**不是**停在 10（旧 bug 会长到 range 上限）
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'revert')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_revert'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aerbien_3')
    ap.add_argument('--param', default='touch_drag2')
    ap.add_argument('--port', type=int, default=10182)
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'验收 revert 语义（{a.model} / {a.param}）')
    print('=' * 94)

    meta = ev("""(()=>{
      const rows=(window.KEY2ROWS_CACHE||{})['%s']||[];
      for(const r of rows){ if(String(r.param)==='%s' && r.kind==='drag')
        return JSON.stringify({revert:r.revert, revert_smooth:r.revert_smooth,
          start_value:r.start_value, range:r.range, def:r.def}); }
      return '{"err":"row not found"}';
    })()""" % (a.model, a.param), 25)
    print(f'\n【真源行】{meta}')

    # 直接模拟一次拖拽：写入中间值 → 触发 onUp 的回弹路径
    print('\n【① 把参数推到中间值 5（模拟拖拽中）】')
    r = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      try{ c.setParameterValueById('%s', 5); c.update(); }catch(e){}
      return JSON.stringify({cur:+c.getParameterValueById('%s')});
    })()""" % (a.param, a.param), 25)
    print(f'  {r}')

    print('\n【② 触发回弹（走产品入口 __l2RevertNow，与 onUp 同一段代码）】')
    r2 = ev("(()=>{ try{ return JSON.stringify({ok:window.__l2RevertNow('%s')}); }"
            "catch(e){ return JSON.stringify({err:''+e}); } })()" % a.param, 25)
    print(f'  {r2}')

    print('\n【③ 逐点采样（**commit 窗口内**，避开帧末 loadParameters 复原）】')
    # ⚠️ 关键仪器约束（§228/§235/§239 已记三次）：外部 `getParameterValueById` 读的是
    #    **帧末 loadParameters() 复原之后**的值，永远读不到 paramExec 写进去的即时值。
    #    ⇒ 采样必须挂在 `__l2CommitWatch`（它在 commit 之后、model.update() 之前取值）。
    ev("(()=>{ window.__l2CommitWatch=new Set(['%s']); window.__l2CommitLast=null; return 1; })()"
       % a.param, 20)
    for ms in (50, 100, 150, 250, 400, 700, 1100):
        time.sleep(0.05)
        v = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          let ext=null; try{ ext=+c.getParameterValueById('%s'); }catch(e){}
          const tw=window.__l2RevertTween? (window.__l2RevertTween['%s']||null) : null;
          const cm=window.__l2CommitLast||null;
          return JSON.stringify({ext, commit: cm, tweak: tw? +tw.v.toFixed(3) : null});
        })()""" % (a.param, a.param), 25)
        print(f'  +{ms}ms  {v}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · `start_value` 应为 0（不是 None —— 那是产物过滤 0 的老 bug）
  · +50/+100ms 时 cur 应仍 ≈5（延迟窗口内不回弹）
  · +400ms 之后 cur 应回到 **0**（startValue）
  · ❌ 若 cur 停在 **10**（range 上限）⇒ 旧 bug 未修（把 revert=100 当目标值）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
