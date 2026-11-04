#!/usr/bin/env python3
"""诊断 `_gateSets(g)` 拿到的 g 是什么。

## 直接暴露中间量
把 `_gateSets` 的入参和结果挂到 window，看实际传进来的 g 与找到的行。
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
PREF = os.path.join(ROOT, '.diag', 'gsd')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='adaerbote_3')
    ap.add_argument('--port', type=int, default=9916)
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

    def ev(expr, t=40, awaitP=False):
        mid[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if awaitP:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate', 'params': params}))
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

    print('=' * 88)
    print(f'_gateSets 诊断（{a.model}）')
    print('=' * 88)

    # 直接查页面内的 KEY2ROWS_CACHE 是否可读
    v = ev("""(()=>{
      const out={keys:[]};
      // KEY2ROWS_CACHE 是模块级 const，未挂 window
      // 用 fetch 重新读一遍对照
      return JSON.stringify({note:'KEY2ROWS_CACHE 未挂 window，改用 fetch 对照'});
    })()""", 20)
    print(f'\n{v}')

    # 播 touch_idle3，然后在 _gateSets 的等价逻辑里手动查
    print(f'\n【1】播 touch_idle3')
    ev("""(()=>{const m=window.__l2ModelRef();
           try{m.internalModel.motionManager.startMotion('touch_idle3',0,3);}catch(e){}
           return 1;})()""", 20)
    time.sleep(2)

    print(f'\n【2】读页面当前门控')
    g = ev("(()=>JSON.stringify(window.__l2Gate(null)))()", 20)
    print(f'  {g}')

    print(f'\n【3】用 fetch 读数据，模拟 _gateSets(touch_idle3)')
    expr = f"""fetch('./ship_l2d_map.json').then(r=>r.json()).then(d=>{{
      const rows=d['{a.model}']||[];
      let en=null, ig=null, hits=0;
      for(const e of rows){{
        const act=e.action||(e.at&&e.at.action);
        if(act!=='touch_idle3') continue;
        hits++;
        const e1=e.enable, i1=e.ignore;
        if(Array.isArray(e1)&&e1.length){{ en=en||[]; for(const x of e1) if(!en.includes(x)) en.push(x); }}
        if(Array.isArray(i1)&&i1.length){{ ig=ig||[]; for(const x of i1) if(!ig.includes(x)) ig.push(x); }}
      }}
      return JSON.stringify({{hits, enLen:en?en.length:0, igLen:ig?ig.length:0,
        enHead: en?en.slice(0,4):null}});
    }})"""
    v3 = ev(expr, 40, awaitP=True)
    print(f'  {v3}')

    print(f'\n【4】当前 currentGroup')
    v4 = ev("""(()=>{
      const m=window.__l2ModelRef?window.__l2ModelRef():null;
      const cg=m?m.internalModel.motionManager.state.currentGroup:null;
      const ids=window.__l2IdleSet?window.__l2IdleSet():[];
      return JSON.stringify({cg, inIdleSet: ids.includes(cg)});
    })()""", 20)
    print(f'  {v4}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · 若 [3] 的 hits>0 且 enLen>0 ⇒ 数据能查到，问题在页面里的 KEY2ROWS_CACHE 或 g 值
  · 若 [2] 的 enable=null 而 [3] 有数据 ⇒ **页面缓存的 keys 与 fetch 的不一致**
    （可能 ASSET_VER 缓存、或 loadShipL2dMap 拿的是旧版）
  · 若 [4] 的 cg 不是 touch_idle3 ⇒ play 被改写或动作已播完回落''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
