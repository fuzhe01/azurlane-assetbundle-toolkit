#!/usr/bin/env python3
"""§355 诊断：`（语音）` 标记为什么不出现（WF-16 第 6 步的 live2d 分支失败原因）。

## 已知
```
产品端 L5185-5192：
  Promise.all([loadVoiceMap(), loadWords(), ...]).then(([m])=>{
    for(const g in map) if(Array.isArray(map[g])&&map[g].length)
      voice[g]=map[g].map(...);
    ...
    fillSel();            ← 回填后重渲染下拉
  });
产品端 L5106：
  sel.innerHTML=groups.map(g=>`<option value="${g}">${g}${voice[g]?'（语音）':''}</option>`)
数据端：skin_voice.json 的 kubo_2 有 l2d.complete / detail / feeling1 ...
探针端：filter(o=>/（语音）/.test(o.textContent)) ⇒ 得 0 个
```

## 本脚本要回答
```
① `voice` 表到底有没有被填充？（读 voice 的组数）
② 下拉里有多少个 `（语音）` 标记？
③ `#l2Voice` 的 pill 文本是什么？（产品自己会写「语音 N 组」）
④ 若 voice 有填充但下拉没标记 ⇒ fillSel() 没被调用 / 调用时 voice 还空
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
    if probe_guard and not probe_guard.acquire('diag_voice_mark'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'vdbg_{int(time.time())}')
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
                        '--remote-debugging-port=10760', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        url + '?ship=kubo_2'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10760/json'))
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] {ok} {secs}s')
    if not ok:
        print('[ERROR] 未就绪（探针故障）')
        ws.close()
        return 3

    # 等下拉出现
    for _ in range(40):
        time.sleep(0.8)
        if ev('(()=>{const s=document.getElementById("l2Motion");'
              'return !!(s&&s.options&&s.options.length>3);})()', 20) is True:
            break
    time.sleep(3.0)

    print('\n=== ① 语音快照（__l2VoiceSnap）===')
    print(' ', ev('(()=>{try{return JSON.stringify(window.__l2VoiceSnap'
                 '?window.__l2VoiceSnap():null);}catch(e){return "ERR";}})()', 25))

    print('\n=== ② 下拉里的（语音）标记 ===')
    print(' ', ev("""(()=>{try{
      const s=document.getElementById('l2Motion');
      const v=[...s.options].filter(o=>/（语音）/.test(o.textContent)).map(o=>o.value);
      return JSON.stringify({nMarked:v.length, first:v.slice(0,8),
                             totalOpts:s.options.length,
                             pint:(document.getElementById('l2Voice')||{}).textContent||''});
    }catch(e){return 'ERR:'+e;}})()""", 25))

    print('\n=== ③ 页面自己的 voice 表（经 wordsOf/voice 出口不可达，用快照推断）===')
    print(' ', ev("""(()=>{try{
      const s=document.getElementById('l2Motion');
      const opts=[...s.options].map(o=>o.textContent);
      return JSON.stringify({sample:opts.slice(0,8)});
    }catch(e){return 'ERR';}})()""", 25))

    print('\n=== ④ skin_voice.json 的 kubo_2.l2d 键（数据侧对照）===')
    try:
        d = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_voice.json'), encoding='utf-8'))
        v = d.get('kubo_2') or {}
        l2d = v.get('l2d') or {}
        print(f'  l2d 组数 {len(l2d)}，前 8: {list(l2d.keys())[:8]}')
    except Exception as e:
        print(f'  ✗ {e}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())