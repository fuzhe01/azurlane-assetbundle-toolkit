#!/usr/bin/env python3
"""§390 定位：`pin=12` 但参数值卡在 `v=3.1167`（曲线中间值）—— pin 为何没生效。

## 现象（本轮实测，稳定复现）
```
实际回待机组: cur=**idle**
settling {"v":3.1167, "pin":12, "cur":"idle"}   ← 两次完全相同 ⇒ 值稳定但**不等于 pin**
❌ 回待机组稳定后必须 ≈12.0
❌ 再等 2.5s 仍保持
❌ 播完 touch_idle24 后应 ≤2（也失败）
```

## 关键线索
```
v = 3.1167 恰好是 touch_idle11 曲线的**中间值**（该曲线 0→4→8→12）
⇒ 可能性 A：曲线**还在播**（动作没停），而 cur 已经是 idle（**状态脱节**）
⇒ 可能性 B：`_wdvSkipIdx` 挡住了 pin（§329 修过，但可能又回来了）
⇒ 可能性 C：让路门判成 'anim' 让路（但 idle 里 ButtHeart1 是 const ⇒ 不该让路）
```

## 判据（三选一，决定性）
```
① 读 `motionManager.state.currentGroup` / `currentPriority` / 队列是否为空
   ⇒ 若 priority>0 或队列非空 ⇒ **动作还在播** ⇒ cur 不可信
② 读 `_wdvSkipIdx` 里是否含 ButtHeart1 的索引
③ 读 `paramExec.getLast()['ButtHeart1']` 的 prio（是否 P_STATE=30）
   + 读 `__l2PinsConstWins` / `__l2PinsSkipByCurve` 计数器
```
"""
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_why_3167'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    try:
        urllib.request.urlopen(URL, timeout=6)
    except Exception as e:
        print(f'✗ 服务器不可用（{e}）')
        return 3

    PREF = os.path.join(ROOT, '.diag', f'why3167_{int(time.time())}_{os.getpid()}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10860', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{URL}?ship=ougen_8'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10860/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ CDP 连不上')
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True,
                                       'awaitPromise': True}}))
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

    ok, secs, _ = cdp_wait.wait_ready(ev, URL, budget=240)
    print(f'[ready] ok={ok} {secs}s')
    if not ok:
        ws.close()
        return 3
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    # 播 touch_idle11 并等回待机组（复现探针的路径）
    print('\n=== 播 touch_idle11，等到 cur 进待机组 ===')
    ev("(()=>{try{window.__l2play('touch_idle11');}catch(e){}return 1;})()", 25)
    dl = time.time() + 30
    cur = ''
    while time.time() < dl:
        r = ev("""(()=>{try{const m=window.__l2ModelRef();
          const mm=m.internalModel.motionManager;
          return JSON.stringify({cur:String((mm.state&&mm.state.currentGroup)||'')});}catch(e){return 'ERR';}})()""", 20)
        try:
            d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            d = {}
        cur = d.get('cur') or ''
        if cur and cur != 'touch_idle11' and ('idle' in cur or 'main' in cur or 'home' in cur):
            break
        time.sleep(0.5)
    print(f'  cur={cur}')

    print('\n=== ① 动作队列状态（cur 是否可信）===')
    print(' ', ev("""(()=>{try{
      const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
      const st=mm.state||{};
      const q=mm._motionQueue||mm.queueManager||null;
      let qlen=null, qinfo=[];
      try{
        if(q&&q._motions){ qlen=q._motions.length;
          qinfo=q._motions.slice(0,3).map(x=>({g:String(x.group||''),
            prio:x.priority, fin:!!x.isFinished})); }
      }catch(e){}
      return JSON.stringify({
        cur:String(st.currentGroup||''), curPrio:st.currentPriority,
        reserved:st.reservedPriority, qlen, qinfo,
        playing:!!st.playing
      });
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ② _wdvSkipIdx 是否含 ButtHeart1 ===')
    print(' ', ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const ix=c.getParameterIndex('ButtHeart1');
      /* _wdvSkipIdx 是闭包变量，只能经计数器间接判断 */
      const dbg = String(window.__l2WdvDbgAny||'');
      return JSON.stringify({ix,
        skipByCurve:window.__l2PinsSkipByCurve||0,
        constWins:window.__l2PinsConstWins||0,
        natureMissing:window.__l2CurveNatureMissing||0,
        pinsSkipIdleCurve:window.__l2PinsSkipIdleCurve||0,
        wdvDbg:String(window.__l2WdvDbg||'')});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ③ paramExec 里 ButtHeart1 的实际值/优先级 ===')
    print(' ', ev("""(()=>{try{
      const pe=(typeof paramExec!=='undefined')?paramExec:null;
      const l=pe&&pe.getLast?pe.getLast():null;
      if(!l) return JSON.stringify({noExec:true});
      const v=l['ButtHeart1'];
      return JSON.stringify({v:(typeof v==='object')?{val:v.val,prio:v.prio}:v,
        nKeys:Object.keys(l).length});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ④ raw core 值（连采 3 帧，看是否在变）===')
    for i in range(3):
        print(' ', ev("""(()=>{try{
          const c=window.__l2CoreRef();
          const ix=c.getParameterIndex('ButtHeart1');
          const raw=c._model.parameters.values;
          return JSON.stringify({v:ix>=0?+raw[ix].toFixed(4):null,
            saved:(ix>=0&&c._savedParameters)?+c._savedParameters[ix].toFixed(4):null});
        }catch(e){return 'ERR';}})()""", 25))
        time.sleep(0.6)

    print('\n=== ⑤ 曲线性质表里 idle 的 ButtHeart1 ===')
    print(' ', ev("(()=>{try{return String((window.__l2CurveNatureOf||function(){return 'no-exit';})('idle','ButtHeart1','ougen_8'));}catch(e){return 'ERR';}})()", 25))

    print('\n=== ⑥ state_sets 的 pin 值（应为 12）===')
    print(' ', ev("""(()=>{try{
      const f=window.__l2TruthFor;
      const r=f?f('touch_idle11'):null;
      return JSON.stringify({truth:r});
    }catch(e){return 'ERR';}})()""", 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())