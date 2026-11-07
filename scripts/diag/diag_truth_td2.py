#!/usr/bin/env python3
"""§363 诊断：`_truthStateFor('touch_idle18')` 为什么没返回 `touch_drag2:1`。

## 现状
```
前端已改（§359）：目标参数 = e.param ?? (param_was_action && action ∈ moc3 ? action : null)
+ `window.__MOC3_PARAMS`（Set，懒加载）

实测案例2：cur=touch_idle18、nat=const、constWins=9、raw=**0**（want=1）
⇒ const 分支走过了，但 pins 里 touch_drag2 不是 1
```

## 三种可能
```
① `__MOC3_PARAMS` 未加载 ⇒ `_own` 为 null ⇒ 回退不生效 ⇒ 那行仍被 continue
② `__MOC3_PARAMS[sk.key]` 的 key 不是 `suweiaitongmeng_3`
③ 回退生效了，但 pins 里写的 1 被更高优先级（P_COSTUME/P_REVERT）或 physics 压掉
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
MODEL = 'suweiaitongmeng_3'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_truth_td2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'tdbg_{int(time.time())}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = 'http://127.0.0.1:8778/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10810', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{url}?ship={MODEL}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10810/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] {ok} {secs}s')
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    print('\n=== ① __MOC3_PARAMS 是否加载 ===')
    print(' ', ev("""(()=>{try{
      const m=window.__MOC3_PARAMS;
      if(!m) return JSON.stringify({loaded:false});
      const own=m['%s'];
      return JSON.stringify({loaded:true, nModels:Object.keys(m).length,
                             hasModel:!!own,
                             nParams:own?own.size:0,
                             isSet:(own instanceof Set),
                             hasTd2:own?own.has('touch_drag2'):null});
    }catch(e){return 'ERR:'+e;}})()""" % MODEL, 30))

    print('\n=== ② __l2TruthFor("touch_idle18") 的实际返回 ===')
    print(' ', ev("""(()=>{try{
      const f=window.__l2TruthFor;
      if(typeof f!=='function') return 'no-exit';
      const r=f('touch_idle18');
      return JSON.stringify({r:r});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ③ 播动作后 pins 表 ===')
    ev("(()=>{try{window.__l2play('touch_idle18');}catch(e){}return 1;})()", 25)
    time.sleep(1.5)
    print(' ', ev("""(()=>{try{
      const as=(window.__actionStatePinsByModel||{})['%s']||{};
      return JSON.stringify({keys:Object.keys(as).slice(0,10), td2:as['touch_drag2']});
    }catch(e){return 'ERR';}})()""" % MODEL, 25))

    print('\n=== ④ raw core 的三个相关参数 ===')
    print(' ', ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const raw=c._model.parameters.values;
      const out={};
      for(const p of ['touch_drag2','touch_drag16','touch_drag17']){
        const i=c.getParameterIndex(p);
        out[p]=(i>=0)?(typeof raw[i]==='number'?+raw[i].toFixed(3):null):'no-idx';
      }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n=== ⑤ touch_drag2 的其它写者（costume / revert）===')
    print(' ', ev("""(()=>{try{
      const cs=(window.__costumePinsByModel||{})['%s']||{};
      return JSON.stringify({costume:Object.keys(cs).slice(0,6),
                             hasTd2:(cs['touch_drag2']!==undefined)?cs['touch_drag2']:'(无)',
                             revertK:Object.keys(window.__l2RevertTween||{}).slice(0,6)});
    }catch(e){return 'ERR:'+e;}})()""" % MODEL, 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())