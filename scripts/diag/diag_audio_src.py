#!/usr/bin/env python3
"""§362 诊断：`audio.src` 是裸文件名还是完整 URL（决定 404 的真因）。

## 两条矛盾的事实
```
① 产品路径 `../Audio/CV2/cv-10144/expedition.ogg` ⇒ HTTP **200 / 44553 B** ✅ 文件存在
② talk_verify 读到：audio={"src": "expedition.ogg", "ev": ["play","error"], "cur": 0}
   ⇒ **src 是裸文件名**！若真如此，它会相对 `gallery_v2/index.html` 解析成
     `gallery_v2/expedition.ogg` ⇒ **404** ⇒ error ⇒ cur 一直 0
```

## 本脚本要判定
```
① `audio.src` / `audio.currentSrc` 的**完整值**
② 该 URL 是否 200
③ `audio.error` 的 code（1=ABORTED 2=NETWORK 3=DECODE 4=SRC_NOT_SUPPORTED）
④ 产品 `voice[g]` 里的 URL 是什么（经 window 出口读）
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
    if probe_guard and not probe_guard.acquire('diag_audio_src'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'adbg2_{int(time.time())}')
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
                        '--remote-debugging-port=10800', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        '--autoplay-policy=no-user-gesture-required',
                        url + '?ship=kubo_2'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10800/json'))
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
    if not ok:
        ws.close()
        return 3
    for _ in range(40):
        time.sleep(0.6)
        r = ev("(()=>{try{const s=document.getElementById('l2Motion');"
               "return !!(s&&s.options&&s.options.length>3);}catch(e){return false;}})()", 20)
        if r is True:
            break
    time.sleep(2.5)

    print('\n=== ① 产品 voice 表里的 URL（经 __l2VoiceSnap 无法读，改用 playVoice 触发）===')
    # 触发一次带语音的动作
    ev("(()=>{try{window.__l2play('complete');}catch(e){}return 1;})()", 25)
    time.sleep(2.5)

    print('\n=== ② 此时 audio 元素的完整 src / currentSrc / error ===')
    r2 = ev("""(()=>{try{
      const a=window.__AUD && window.__AUD[window.__AUD.length-1];
      if(!a) return 'no-audio-el';
      return JSON.stringify({
        src:String(a.src||''),
        currentSrc:String(a.currentSrc||''),
        readyState:a.readyState, networkState:a.networkState,
        cur:+a.currentTime.toFixed(3),
        paused:a.paused,
        err:a.error?String(a.error.code)+':'+String(a.error.message||''):null,
        dur:(isFinite(a.duration)?+a.duration.toFixed(2):null)
      });
    }catch(e){return 'ERR:'+e;}})()""", 30)
    print(f'  {r2}')

    print('\n=== ③ 直接 fetch 那个 src（验 HTTP）===')
    r3 = ev("""(async()=>{try{
      const a=window.__AUD && window.__AUD[window.__AUD.length-1];
      if(!a||!a.src) return 'no-src';
      const r=await fetch(a.src,{method:'GET'});
      const b=await r.arrayBuffer();
      return JSON.stringify({url:String(a.src).slice(-60), status:r.status,
                             bytes:b.byteLength, ctype:r.headers.get('content-type')});
    }catch(e){return 'ERR:'+e;}})()""", 40)
    print(f'  {r3}')

    print('\n=== ④ 裸 Audio 能否解码该 URL ===')
    r4 = ev("""(async()=>{try{
      const u=new URL('../Audio/CV2/cv-10144/expedition.ogg', location.href).href;
      const a=new Audio();
      a.src=u;
      let rej=null;
      try{ await a.play(); }catch(e){ rej=String(e&&e.name||e); }
      await new Promise(r=>setTimeout(r,1500));
      return JSON.stringify({url:u.slice(-50), rej,
        readyState:a.readyState, cur:+a.currentTime.toFixed(3),
        err:a.error?String(a.error.code)+':'+String(a.error.message||''):null,
        dur:(isFinite(a.duration)?+a.duration.toFixed(2):null),
        canOgg:a.canPlayType('audio/ogg; codecs="vorbis"')});
    }catch(e){return 'ERR:'+e;}})()""", 45)
    print(f'  {r4}')

    print('\n=== ⑤ 音频输出设备 ===')
    print(' ', ev("""(async()=>{try{
      const d=await navigator.mediaDevices.enumerateDevices();
      const o=d.filter(x=>x.kind==='audiooutput');
      return JSON.stringify({nOut:o.length, labels:o.map(x=>x.label||'(空)').slice(0,3)});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())