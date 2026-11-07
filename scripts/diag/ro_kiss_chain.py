#!/usr/bin/env python3
"""只读：#2 唇印（KissShow）为什么在「该看见的动作」里看不见。

## 真源（已确认）
```
KissShow  listener_data.change = [[2,["touch_idle12"],7], [2,["touch_idle24"],0]]
⇒ 播 touch_idle12 时 KissShow = 7   （唇印全显）
⇒ 播 touch_idle24 时 KissShow = 0   （隐藏）
```
前端已有 `state_sets` 接入（`_truthStateFor` / `captureActionState`）。

## 可能失效点
```
① `touch_idle12` 这个动作组在 model3 里不存在（名字对不上）
② `captureActionState` 被调用的时机不对（播完才调，或根本没调）
③ `KissShow` 的值被 `stateApply` 的 `_pointFlag`/`_com.active` 拦掉
④ `KissShow` 不在 STOGS 里，pins 写不进去
```
## 判据（commit 内采样）
逐个动作播放 + 采样 `KissShow` 的 commit 值。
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
PREF = os.path.join(ROOT, '.diag', 'kiss')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

# 真源 state_sets 里表态的动作 + 对照
CASES = ['touch_idle12', 'touch_idle24', 'touch_idle11', 'idle', 'idle9', 'touch_drag1']


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_kiss_chain'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10174)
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'只读：KissShow 在真源表态动作下的实际值（{a.model}）')
    print('=' * 94)

    print(f'\n【① 真源数据核对】')
    v = ev("""(()=>{
      const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
      const ix=c.getParameterIndex('KissShow');
      const mi=c.getParameterMinimumValue(ix), mx=c.getParameterMaximumValue(ix);
      return JSON.stringify({exists: ix>=0, idx:ix, min:mi, max:mx,
        cur:+c.getParameterValueByIndex(ix)});
    })()""", 30)
    print(f'  KissShow: {v}')

    print(f'\n【② 前端 state_sets 数据是否读到】')
    v2 = ev("""(()=>{
      // KEY2ROWS_CACHE 是闭包变量，借 __l2ActionFor 探不到 state_sets
      // 改从 window.__paramDrawables 之类看有没有别的出口
      const out={hasExit: typeof window.__l2StateSets};
      return JSON.stringify(out);
    })()""", 25)
    print(f'  {v2}')

    print(f'\n【③ 逐动作采样 KissShow（commit 内）】')
    print(f'  {"动作":<16}{"commit 值":<12}{"外部读":<10}{"唇印件 op"}')

    for pose in CASES:
        ev("(()=>{ window.__l2CommitWatch=new Set(['KissShow']); window.__l2CommitLast=null; return 1; })()", 20)
        r = ev("(()=>{ try{ return JSON.stringify({ok:window.__l2play(%s)}); }catch(e){ return JSON.stringify({err:''+e}); } })()" % json.dumps(pose), 30)
        time.sleep(1.6)
        commit = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
        ext = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const ix=c.getParameterIndex('KissShow');
          return JSON.stringify({v:+c.getParameterValueByIndex(ix),
            saved: c._savedParameters? +c._savedParameters[ix]:null});
        })()""", 25)
        # 唇印件：找 KissShow 驱动的件，看它们的 op
        ops = ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const PD=(window.PARAM_DRAWABLES||{})['%s']||{};
          const idxs=(PD['KissShow']||[]).slice(0,8);
          const o={};
          for(const i of idxs){ try{ o[i]=+c.getDrawableOpacity(i).toFixed(2); }catch(e){} }
          return JSON.stringify(o);
        })()""" % a.model, 25)
        print(f'  {pose:<16}{str(commit)[:24]:<12}{str(ext)[:28]:<10}{str(ops)[:50]}')
        if isinstance(r, str) and 'err' in r:
            print(f'      播放失败: {r}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · `touch_idle12` 的 commit 若是 7 ⇒ 机制生效（那问题在"看不见"而非"没设值"）
  · 若是 0 或 null ⇒ `captureActionState` 没被调 / 该组名对不上
  · 唇印件 op 全 0 而 KissShow=7 ⇒ 还有别的开关（另一参数或 part opacity）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
