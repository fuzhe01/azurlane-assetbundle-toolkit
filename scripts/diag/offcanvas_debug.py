#!/usr/bin/env python3
"""诊断：为什么 l2d_hit_offcanvas.py 返回 NoneType（页面 JS 取值失败）。

## 背景
回滚 C4 后重跑 §51 的验证脚本仍报：
```
qiershazhi_2: 解析失败 the JSON object must be str, bytes or bytearray, not NoneType
```
`NoneType` 说明 `Runtime.evaluate` 的 `result.value` 是 None
（可能是异常、也可能是 Promise 未 await）。

## 要查的
1. `typeof openShip` / `typeof setSkin` / `typeof buildSkinList` 在当前页面里是否可见
2. `GALLERY.ships` 是否存在
3. 直接调 JS 看返回什么
4. 是否有 `exceptionDetails`

用法:
  py -3 scripts/diag/offcanvas_debug.py --model qiershazhi_2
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PROFILE = os.path.join(ROOT, '.diag', 'chrome_offdbg')
PORT = 9385


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PROFILE, exist_ok=True)
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          f"Where-Object {{ $_.CommandLine -like '*{PROFILE.replace(chr(92), chr(92)*2)}*' }} | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={PORT}',
                        '--remote-allow-origins=*', f'--user-data-dir={PROFILE}',
                        '--no-first-run', '--no-default-browser-check',
                        '--disable-background-timer-throttling',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1600,1000',
                        'http://127.0.0.1:8777/gallery_v2/index.html'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json'))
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

    _id = [0]

    def ev(expr, timeout=120, await_promise=False):
        _id[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if await_promise:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': _id[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + timeout
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == _id[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:300]}
                return r.get('result', {}).get('value')
        return None

    print('=' * 84)
    print('offcanvas 脚本失败诊断')
    print('=' * 84)

    # 1. 环境可见性
    v = ev("""(()=>{
      return JSON.stringify({
        hasGALLERY: typeof window.GALLERY,
        ships: (window.GALLERY && window.GALLERY.ships) ? window.GALLERY.ships.length : -1,
        openShip: typeof openShip,
        setSkin: typeof setSkin,
        buildSkinList: typeof buildSkinList,
        wOpenShip: typeof window.openShip,
        HITUSE: typeof window.__L2_HITUSE,
        HITSHOW: typeof window.__L2_HITSHOW,
      });
    })()""")
    print(f'\n【1】环境可见性')
    print(f'  {v}')

    # 2. 找模型
    v2 = ev(f"""(()=>{{
      if(!window.GALLERY || !window.GALLERY.ships) return JSON.stringify({{err:'no GALLERY.ships'}});
      const key='{a.model}';
      for(const s of GALLERY.ships){{
        const k=s.skins.find(x=>x.key===key);
        if(k && s.live2dSkins && s.live2dSkins.includes(key))
          return JSON.stringify({{found:true, ship:s.name, id:s.id}});
      }}
      // 退一步：只按 key 找
      for(const s of GALLERY.ships){{
        const k=s.skins.find(x=>x.key===key);
        if(k) return JSON.stringify({{found:'skin-only', ship:s.name, l2d: (s.live2dSkins||[]).slice(0,5)}});
      }}
      return JSON.stringify({{found:false}});
    }})()""")
    print(f'\n【2】找模型 {a.model}')
    print(f'  {v2}')

    # 3. 试 openShip（不包 async）
    v3 = ev(f"""(()=>{{
      try{{
        if(typeof openShip!=='function') return JSON.stringify({{err:'openShip not visible'}});
        const key='{a.model}';
        let ship=null;
        for(const s of GALLERY.ships){{ if(s.skins.find(x=>x.key===key)) {{ ship=s; break; }} }}
        if(!ship) return JSON.stringify({{err:'ship not found'}});
        openShip(ship);
        return JSON.stringify({{ok:true, ship:ship.name}});
      }}catch(e){{ return JSON.stringify({{err:''+e}}); }}
    }})()""")
    print(f'\n【3】直接调 openShip（同步）')
    print(f'  {v3}')

    # 4. 若 openShip 生效，等模型
    if isinstance(v3, str) and '"ok":true' in v3.replace(' ', ''):
        for i in range(30):
            time.sleep(1)
            chk = ev("""(()=>{
              const L=(typeof l2State!=='undefined')?l2State:null;
              return !!(L && L.app && L.app.stage && L.app.stage.children[0]
                        && L.app.stage.children[0].internalModel);
            })()""")
            if chk is True:
                print(f'\n【4】模型已就绪（等 {i+1}s）')
                break
        else:
            print('\n【4】模型 30 秒未就绪')

    # 5. 读判定区状态
    v5 = ev("""(()=>{
      try{
        const L=(typeof l2State!=='undefined')?l2State:null;
        if(!L||!L.app) return JSON.stringify({err:'no l2State'});
        const mdl=L.app.stage.children[0], im=mdl.internalModel;
        const use = window.__L2_HITUSE ? window.__L2_HITUSE() : null;
        const show = window.__L2_HITSHOW ? window.__L2_HITSHOW() : null;
        return JSON.stringify({
          USE: Array.isArray(use)?use.length:use,
          SHOW: Array.isArray(show)?show.length:show,
          USE_first: Array.isArray(use)?use.slice(0,5):null,
          ppu: im.pixelsPerUnit,
          cux: im.width/(im.pixelsPerUnit||1),
        });
      }catch(e){return JSON.stringify({err:''+e});}
    })()""")
    print(f'\n【5】判定区状态（回滚后 USE 应恢复为 44）')
    print(f'  {v5}')

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
