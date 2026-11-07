#!/usr/bin/env python3
"""验收：跨会话记住上次待机姿态（真源 `live2d.lua:851-947`）。

## 真源
```
l2d_<skinId>_<shipId>_idle_index    ← 待机变体号（live2dconst.lua:15-17）
saveLive2dData: SaveL2dIdle(skinId, shipId, idleIndex)
loadLive2dData: GetL2dSaveData → changeIdleIndex(slot1)
```

## 判据（三步）
```
① 播 idle9 → localStorage 里出现 `l2d_<key>_<ship>_idle_index = 9`
② 重开页面（新 tab / 同 profile，localStorage 保留）
   → 开场 login 播完后**自动切到 idle9**（提示文案「恢复上次姿态 → idle9」）
③ 阴性对照：`__l2UserPicked=true` 后再重开 ⇒ **不应恢复**（用户已表达意图）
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
PREF = os.path.join(ROOT, '.diag', 'pose')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_pose_resume'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10186)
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

    def launch(url_suffix=''):
        chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                            f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                            f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                            '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                            '--window-size=1400,1000',
                            f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}{url_suffix}'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def connect():
        for _ in range(90):
            try:
                tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
                tt = [x['webSocketDebuggerUrl'] for x in tabs
                      if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
                if tt:
                    return websocket.create_connection(tt[0], timeout=180, max_size=None)
            except Exception:
                pass
            time.sleep(0.5)
        return None

    def mk(ws):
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
        return ev

    def ready(ev):
        for _ in range(70):
            time.sleep(0.8)
            if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
                  "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
                return True
        return False

    # ── 第 1 轮：播 idle9，确认写入 ──
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    print('=' * 90)
    print(f'验收：跨会话记住待机姿态（{a.model} / {a.pose}）')
    print('=' * 90)
    print('\n【① 第 1 轮：播 idle9，写入 localStorage】')
    launch()
    ws = connect()
    if ws is None:
        print('✗ 连不上')
        return 2
    ev = mk(ws)
    ready(ev)
    time.sleep(3)
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(2.5)
    keys = ev("""(()=>{
      const o={};
      for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i);
        if(k && k.indexOf('l2d_')===0) o[k]=localStorage.getItem(k); }
      return JSON.stringify(o);
    })()""", 25)
    print(f'  localStorage 里的 l2d_ 键: {keys}')
    cur = ev("""(()=>{ const mm=window.__l2ModelRef().internalModel.motionManager;
        return JSON.stringify({cg:(mm.state&&mm.state.currentGroup)||''}); })()""", 25)
    print(f'  当前 cg: {cur}')
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)

    # ── 第 2 轮：重开页面，应自动恢复 ──
    print('\n【② 第 2 轮：重开页面（localStorage 保留）⇒ 应自动恢复】')
    launch('&_t=' + str(int(time.time() * 1000)))
    ws = connect()
    if ws is None:
        print('✗ 连不上')
        return 2
    ev = mk(ws)
    ready(ev)
    time.sleep(5)
    for i in range(4):
        r = ev("""(()=>{ const mm=window.__l2ModelRef().internalModel.motionManager;
            const cg=(mm.state&&mm.state.currentGroup)||'';
            const pill=(document.getElementById('l2Hit')||{}).textContent||'';
            return JSON.stringify({cg, pill}); })()""", 25)
        print(f'  第 {i+1} 次采样: {r}')
        time.sleep(1.2)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 第 1 轮应看到 `l2d_<key>_<ship>_idle_index = 9`（或 idle9 对应的号）
  · 第 2 轮开场后 cg 应为 **idle9**（不是 login/idle），pill 显示「恢复上次姿态 → idle9」
  · ❌ 若 cg 一直是 login/idle ⇒ 恢复没有生效''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
