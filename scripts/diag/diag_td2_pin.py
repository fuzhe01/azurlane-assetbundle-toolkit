#!/usr/bin/env python3
"""§357c 诊断：`touch_idle18/touch_drag2` 的 pin=1 为什么没写进 core（raw=0）。

## 已知
```
state_sets[touch_idle18] = {touch_drag2:1, touch_drag16:1, touch_drag17:1}  ← 数据正确
curve_nature[touch_idle18][touch_drag2] = 'const'                          ← 性质正确
实测：constWins=9、missing=0、skip=0、raw=**0**（期望 1）
⇒ const 分支**走过了**，但写进去的值不是 1
```

## 三种可能
```
① `as[k]` 的值不是 1（pins 表里 touch_drag2 被别的值覆盖，或被 COSTUME/REVERT 层压过）
② 优先级问题：别的 put 优先级更高（P_COSTUME=40 > P_STATE=30）
③ core 里 touch_drag2 的写入被 Physics 或别的东西改回 0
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
    if probe_guard and not probe_guard.acquire('diag_td2_pin'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'ct4dbg_{int(time.time())}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:8778/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10790', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{url}?ship={MODEL}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10790/json'))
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] {ok} {secs}s')
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)
    # 等表
    for _ in range(30):
        r = ev("(()=>{try{const cn=window.__CURVE_NATURE;const m=cn&&cn.models&&cn.models['%s'];"
               "return !!(m&&m['touch_idle18']);}catch(e){return false;}})()" % MODEL, 20)
        if r is True:
            break
        time.sleep(0.8)

    print('\n=== 播 touch_idle18 ===')
    ev("(()=>{try{window.__l2play('touch_idle18');}catch(e){}return 1;})()", 25)
    time.sleep(1.5)

    print('\n=== ① pins 表里 touch_drag2 的值 ===')
    print(' ', ev("""(()=>{try{
      const as=(window.__actionStatePinsByModel||{})['%s']||{};
      const g=as['touch_idle18']||as['idle']||null;
      /* 直接看 pin 表结构 */
      const keys=Object.keys(as).slice(0,6);
      return JSON.stringify({asKeys:keys, td2:(as['touch_drag2']!==undefined?as['touch_drag2']:'(无此键)')});
    }catch(e){return 'ERR:'+e;}})()""" % MODEL, 25))

    print('\n=== ② paramExec 的 last 里 touch_drag2 ===')
    print(' ', ev("""(()=>{try{
      const pe=(typeof paramExec!=='undefined')?paramExec:null;
      if(!pe||!pe.getLast) {
        const w=window.__l2ExecDump?window.__l2ExecDump():null;
        return JSON.stringify({noParamExec:true, dump:w?Object.keys(w).slice(0,8):null});
      }
      const l=pe.getLast()||{};
      const v=l['touch_drag2'];
      return JSON.stringify({v:(typeof v==='object')?v:v});
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n=== ③ raw core 值 + 该参数的优先级链 ===')
    print(' ', ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const i=c.getParameterIndex('touch_drag2');
      const raw=c._model&&c._model.parameters&&c._model.parameters.values;
      const rawV=(raw&&i>=0)?raw[i]:null;
      const save=(c._savedParameters&&i>=0)?c._savedParameters[i]:null;
      return JSON.stringify({ix:i, raw:(typeof rawV==='number')?+rawV.toFixed(3):null,
                             saved:(typeof save==='number')?+save.toFixed(3):null});
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n=== ④ 该参数是否在 skip 集 / 是否有 costume pin ===')
    print(' ', ev("""(()=>{try{
      const cs=(window.__costumePinsByModel||{})['%s']||{};
      return JSON.stringify({costume_td2:(cs['touch_drag2']!==undefined?cs['touch_drag2']:'(无)'),
                             costumeKeys:Object.keys(cs).slice(0,6),
                             revert:(typeof __l2RevertTween!=='undefined'?(Object.keys(__l2RevertTween).length):null)});
    }catch(e){return 'ERR:'+e;}})()""" % MODEL, 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())