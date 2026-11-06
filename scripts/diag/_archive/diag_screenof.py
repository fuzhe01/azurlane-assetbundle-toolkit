#!/usr/bin/env python3
"""诊断：`__L2_SCREENOF(draw)` 为什么对 qiershazhi_2 的 12 个候选全返回 null。"""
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
PREF = os.path.join(ROOT, '.diag', 'scro')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    ap.add_argument('--port', type=int, default=10226)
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
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 88)
    print(f'诊断 __L2_SCREENOF（{a.model}）')
    print('=' * 88)

    info = ev("""(()=>{
      try{
        const m=window.__l2ModelRef(); const im=m.internalModel;
        return JSON.stringify({
          cur: (im.motionManager.state||{}).currentGroup||'',
          groups: Object.keys(im.motionManager.definitions||{}).length,
          hitAreas: (im.settings&&im.settings.hitAreas||[]).map(h=>h.Id+':'+h.Name).slice(0,12),
          probe: typeof window.__L2_SCREENOF,
          hitAll: typeof window.__L2_HITALL,
          localHit: typeof window.__localHit
        });
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'\n【页面信息】{info}')

    # 对 3 个候选逐个查：直接调 localHit 看网格中心是否有命中
    for d in ('TouchDrag2', 'TouchDrag4', 'TouchDrag6'):
        r = ev("""(()=>{
          try{
            const out={draw:%s};
            out.screenOf = (window.__L2_SCREENOF? window.__L2_SCREENOF(%s) : 'no-probe');
            /* 直接在画布中心试 localHit */
            const w=document.getElementById('l2wrap'); const rc=w.getBoundingClientRect();
            out.centerHit = (typeof window.__localHit==='function')
              ? String(window.__localHit(rc.left+rc.width/2, rc.top+rc.height/2)) : 'no-localHit';
            /* HITALL 里有没有这个名字 */
            if(window.__L2_HITALL){
              const all=window.__L2_HITALL(rc.left+rc.width/2, rc.top+rc.height/2);
              out.hitAll = all && all.length? all.slice(0,6) : null;
            }
            return JSON.stringify(out);
          }catch(e){ return JSON.stringify({err:''+e}); }
        })()""" % (json.dumps(d), json.dumps(d)), 40)
        print(f'  {d}: {r}')

    # 切到 idle 再试（可能当前在 login 入场姿态，网格不可见）
    print('\n【切到 idle 后重试】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.8)
    for d in ('TouchDrag2', 'TouchDrag4'):
        r = ev("(()=>{ try{ const p=window.__L2_SCREENOF(%s);"
                "return p? JSON.stringify(p):'null'; }catch(e){ return 'ERR:'+e; } })()"
                % json.dumps(d), 60)
        print(f'  {d}: {r}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
