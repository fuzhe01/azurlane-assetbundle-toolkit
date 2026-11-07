#!/usr/bin/env python3
"""§355c 诊断：headless 里 `<audio>.play()` 后 `currentTime` 为什么不推进。

## 已知
```
talk_verify 判据：`currentTime > 0.05`（L184/L300）
实测：audio={"src":"expedition.ogg","ev":["play","error"],"cur":**0**,...}
  ⇒ **ev 里有 "error"** ⇒ 音频加载/解码失败
  ⇒ headless Edge 常无音频输出设备 ⇒ 这是**环境**，不是产品
```

## 要区分三件事
```
① play() 被调用了吗（ev 里有 'play'）✅ 已有
② play() 的 promise 被 reject 了吗（NotSupported / NotAllowed）
③ 文件本身能 fetch 吗（HTTP 200 + 可解码）
⇒ 若 ①✅ ②被拒 via 'NotSupported' ⇒ headless 无音频设备（环境）
⇒ 若 ③ 就 404 ⇒ 真缺陷（数据没导出）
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


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_audio_playback'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    # 先测文件本身能否取到
    src = 'Audio/CV2/cv-10144/expedition.ogg'
    u = f'http://127.0.0.1:8778/gallery_v2/{src}'
    print('=== ① 音频文件 HTTP ===')
    try:
        r = urllib.request.urlopen(u, timeout=8)
        print(f'  HTTP {r.status}  {len(r.read())} B  {u}')
    except Exception as e:
        print(f'  ✗ {e}')

    PREF = os.path.join(ROOT, '.diag', f'adbg_{int(time.time())}')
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
                        '--remote-debugging-port=10770', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        '--autoplay-policy=no-user-gesture-required',
                        url + '?ship=kubo_2'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10770/json'))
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
    print(f'\n=== ② 页面就绪 {ok} {secs}s ===')
    if not ok:
        ws.close()
        return 3
    time.sleep(2.0)

    print('\n=== ③ 裸 Audio 元素能不能播（不经产品）===')
    r3 = ev("""(async()=>{
      try{
        const a=new Audio();
        a.src=%s;
        const p=a.play();
        let rej=null;
        try{ await p; }catch(e){ rej=String(e&&e.name||e); }
        await new Promise(r=>setTimeout(r,1200));
        return JSON.stringify({canPlay:a.canPlayType('audio/ogg')||'(空)',
                               ready:a.readyState, cur:+a.currentTime.toFixed(3),
                               err:a.error?String(a.error.code)+':'+String(a.error.message):null,
                               rejected:rej, dur:(isFinite(a.duration)?+a.duration.toFixed(2):null)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(u), 40)
    print(f'  {r3}')

    print('\n=== ④ 产品自己的 Audio 元素 ===')
    r4 = ev("""(()=>{try{
      const el=window.__AUD&&window.__AUD[0];
      if(!el) return 'no-__AUD';
      return JSON.stringify({ready:el.readyState, cur:+el.currentTime.toFixed(3),
                             err:el.error?String(el.error.code):null,
                             src:String(el.src||'').slice(-40)});
    }catch(e){return 'ERR:'+e;}})()""", 25)
    print(f'  {r4}')

    print('\n=== ⑤ 音频设备枚举 ===')
    r5 = ev("""(async()=>{try{
      if(!navigator.mediaDevices||!navigator.mediaDevices.enumerateDevices)
        return JSON.stringify({err:'no-enumerateDevices'});
      const d=await navigator.mediaDevices.enumerateDevices();
      const o=d.filter(x=>x.kind==='audiooutput');
      return JSON.stringify({nOut:o.length, labels:o.map(x=>x.label||'(空)').slice(0,4)});
    }catch(e){return 'ERR:'+e;}})()""", 30)
    print(f'  {r5}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())