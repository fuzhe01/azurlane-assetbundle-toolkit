#!/usr/bin/env python3
"""诊断：`__l2CostumeById('Stock1',1)` 为什么没生效（Stock2 却能生效）。

## 已排除
```
· 曲线分布：Stock1/Stock2 完全一样（idle/idle2/touch_drag3 都有，idle3/idle9 都没有）
· 源表定义：两者都是 range=[0,1] sv=0 circle:true target:1（touch_drag3/touch_drag4）
```
## 本脚本要读的（探针之前漏掉的关键字段）
```
① costumeToggle 的返回值 `ret`（它决定了成功/失败原因）
② 装扮 pin 表里 Stock1 / Stock2 的**实际 pin 值**
③ core 里两者的 min/max（range 若不匹配，写值会被夹）
④ COSTUME 表里 Stock1 条目的完整字段（可能缺 hi/lo/target）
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
PREF = os.path.join(ROOT, '.diag', 'stock1')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_stock1'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10540)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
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
                    return '__EXC:' + str(det.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 96)
    print('诊断 Stock1 vs Stock2 的差异')
    print('=' * 96)

    # ① COSTUME 表条目 + core range
    print('\n【① COSTUME 条目与 core range】')
    r = ev("""(()=>{
      try{
        const c=window.__l2CoreRef();
        const out={};
        for(const n of ['Stock1','Stock2','ShoseOff']){
          const ix=c.getParameterIndex(n);
          const o={ix:ix};
          if(ix>=0){
            o.min=+c.getParameterMinimumValue(ix).toFixed(3);
            o.max=+c.getParameterMaximumValue(ix).toFixed(3);
            o.def=+c.getParameterDefaultValue(ix).toFixed(3);
            o.cur=+c.getParameterValueByIndex(ix).toFixed(3);
          }
          out[n]=o;
        }
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r}')

    # ② 调用前后：ret / pin / core
    for pid in ('Stock1', 'Stock2'):
        print(f'\n【② 调 __l2CostumeById({pid}, 1)】')
        # 先归 0
        ev("(()=>{ try{ window.__l2CostumeById(%s, 0); }catch(e){} return 1; })()" % json.dumps(pid), 25)
        time.sleep(1.0)
        pre = ev("""(()=>{
          try{
            const c=window.__l2CoreRef();
            const pins=(window.__costumePinsByModel||{})[window.__l2ModelRef().internalModel.settings.name]||{};
            const pm=(window.__costumePinsByModel||{});
            const keys=Object.keys(pm);
            const k=keys[0]||'';
            const p=(pm[k]||{})[%s];
            const ix=c.getParameterIndex(%s);
            return JSON.stringify({cur:(ix>=0)?+c.getParameterValueByIndex(ix).toFixed(3):null,
                                   pin:(p!==undefined)?p:null, pinModel:k});
          }catch(e){ return 'ERR:'+e; }
        })()""" % (json.dumps(pid), json.dumps(pid)), 30)
        print(f'  归 0 后: {pre}')

        ret = ev("(()=>{ try{ return JSON.stringify(window.__l2CostumeById(%s, 1)); }"
                 "catch(e){ return 'ERR:'+e; } })()" % json.dumps(pid), 30)
        print(f'  设置返回值: {ret}')
        time.sleep(1.2)
        post = ev("""(()=>{
          try{
            const c=window.__l2CoreRef();
            const pm=(window.__costumePinsByModel||{});
            const k=Object.keys(pm)[0]||'';
            const p=(pm[k]||{})[%s];
            const ix=c.getParameterIndex(%s);
            return JSON.stringify({cur:(ix>=0)?+c.getParameterValueByIndex(ix).toFixed(3):null,
                                   pin:(p!==undefined)?p:null});
          }catch(e){ return 'ERR:'+e; }
        })()""" % (json.dumps(pid), json.dumps(pid)), 30)
        print(f'  1.2s 后: {post}')

    print('\n' + '=' * 96)
    print('【判读】')
    print('=' * 96)
    print('''  · 若 ret 里 ret.ok=false 或 err ⇒ 看具体原因（NO_ITEM / range / 类型）
  · 若 pin 有值但 cur=0 ⇒ 曲线/别的通道在压 pin
  · 若 pin 仍是 null/旧值 ⇒ costumeToggle 没写进 pin（写值路径有问题）
  · 若 core min/max 与 [0,1] 不符 ⇒ 写值被夹''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())