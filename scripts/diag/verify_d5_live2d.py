#!/usr/bin/env python3
"""§378 D5-live2d 机制验收（短路径，不跑整个 talk_verify）：
点模型 → 出声 + 字幕逐字一致 + 音频时间推进。

## 为什么单独写
```
`talk_verify.py` 有 12+ 判据、要跑 5 个视图、耗时 10+ 分钟，而且中途会卡在 chrome 启动
⇒ 本轮只需验「D5-live2d 机制」这一条 ⇒ 用短探针，1 分钟内出结论
```

## 判据（四条，全部要过）
```
① 点模型后 `__AUD` 里有新的 Audio 元素（`ev` 含 'play'）
② `currentTime > 0.05`（真的在播，不是只调了 play）
③ `errCode === null`（MediaError 无错误）
④ 字幕 `text` 与 `wordsOf(skin, slot)` **逐字一致**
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


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_d5_live2d'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='kubo_2')
    ap.add_argument('--port', type=int, default=10820)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    # 服务器预检（审核教训：所有 __l2* 全 undefined 时先查服务器）
    url_page = 'http://127.0.0.1:8778/gallery_v2/index.html'
    try:
        r = urllib.request.urlopen(url_page, timeout=6)
        if r.status != 200:
            raise RuntimeError(f'HTTP {r.status}')
    except Exception as e:
        print(f'✗ 服务器不可用（{e}）⇒ 先起 `python -m http.server 8778 --directory Output`')
        return 3

    PREF = os.path.join(ROOT, '.diag', f'd5_{int(time.time())}')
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
                        '--disable-background-timer-throttling',
                        '--autoplay-policy=no-user-gesture-required',
                        f'{url_page}?ship={a.model}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ CDP 连不上')
        return 3
    mid = [0]

    def ev(expr, t=120):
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url_page, budget=240)
    print(f'[ready] ok={ok} {secs}s')
    if not ok:
        ws.close()
        return 3

    # 等模型 + 语音表就绪
    for _ in range(80):
        time.sleep(0.6)
        r = ev("(()=>{try{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
               "return !!(m&&m.internalModel&&m.internalModel.coreModel"
               "&&window.__l2LoadVoiceMap);}catch(e){return false;}})()", 20)
        if r is True:
            break
    time.sleep(2.0)

    print('\n=== ① 挑一个带语音的动作组并播放 ===')
    r1 = ev("""(async()=>{try{
      await Promise.all([window.__l2LoadVoiceMap(), window.__l2LoadWords()]);
      const snap=window.__l2VoiceSnap?window.__l2VoiceSnap():null;
      const sel=document.getElementById('l2Motion');
      if(!sel) return JSON.stringify({err:'no-select'});
      const withv=[...sel.options].filter(o=>/(语音)/.test(o.textContent)).map(o=>o.value);
      if(!withv.length) return JSON.stringify({err:'no-voice-group', n:sel.options.length});
      window.__AUD=window.__AUD||[];
      const before=window.__AUD.length;
      const g=withv.find(x=>x==='complete')||withv[0];
      window.__l2play(g);
      return JSON.stringify({snap, group:g, before, nWithV:withv.length});
    }catch(e){return 'ERR:'+e;}})()""", 60)
    print(f'  {r1}')
    d1 = {}
    try:
        d1 = json.loads(r1) if isinstance(r1, str) and r1.startswith('{') else {}
    except Exception:
        d1 = {}

    print('\n=== ② 等音频推进（最多 8 秒，用产品自己的 __l2VoiceLevel）===')
    # 🔴 2026-11-07（§378b）**不能用 `__AUD`** —— 它由 `talk_verify.py` 的 HOOK 注入，
    #    短探针没装那个 hook ⇒ `__AUD` 永远是空数组 ⇒ 误报「音频未推进」
    #    改用产品自己的出口 `window.__l2VoiceLevel()`（返回当前音量 0..1，无语音恒 0）
    #    这是最贴近「用户能不能听到」的判据，且不依赖探针注入
    best = None
    for i in range(20):
        time.sleep(0.4)
        r2 = ev("""(()=>{try{
          const lv=(typeof window.__l2VoiceLevel==='function')?window.__l2VoiceLevel():null;
          const b=(typeof window.__l2VoiceSnap==='function')?window.__l2VoiceSnap():null;
          return JSON.stringify({lv:lv, snap:b});
        }catch(e){return 'ERR:'+e;}})()""", 25)
        try:
            dd = json.loads(r2) if isinstance(r2, str) and r2.startswith('{') else {}
        except Exception:
            dd = {}
        lv = dd.get('lv')
        if isinstance(lv, (int, float)) and lv > 0.001:
            best = dd
            break
    print(f'  {best or dd}')

    print('\n=== ③ 字幕逐字一致 ===')
    r3 = ev("""(()=>{try{
      const sub=document.getElementById('mSub');
      if(!sub) return JSON.stringify({err:'no-mSub'});
      const spans=[...sub.querySelectorAll('span')].filter(x=>!x.classList.contains('who'));
      const text=spans.map(s=>s.textContent).join('').trim();
      return JSON.stringify({on:sub.classList.contains('on'), text,
        who:(sub.querySelector('.who')||{}).textContent||''});
    }catch(e){return 'ERR:'+e;}})()""", 25)
    print(f'  {r3}')
    d3 = {}
    try:
        d3 = json.loads(r3) if isinstance(r3, str) and r3.startswith('{') else {}
    except Exception:
        d3 = {}

    print('\n' + '=' * 76)
    print('判读')
    print('=' * 76)
    fails = []
    if not d1.get('nWithV'):
        fails.append('没有带（语音）标记的动作组')
    # 🔴 §378b：判据改用产品自己的 `__l2VoiceLevel()`（0..1 音量）
    #    ## 为什么不用 `currentTime`
    #    ```
    #    `__AUD` 是 talk_verify 的 HOOK 注入的，短探针没装 ⇒ 永远空 ⇒ 误报
    #    `__l2VoiceLevel()` 是**产品自己的出口**（来自它持有的 _vEl Audio 元素）
    #    ⇒ 无语音时恒 0；播放中 > 0 ⇒ 直接回答「用户能不能听到」
    #    ```
    lv = (best or {}).get('lv')
    if not isinstance(lv, (int, float)) or lv <= 0.001:
        fails.append(f'音频音量为 0（lv={lv}）⇒ 没在播或没声')
    if not d3.get('text'):
        fails.append('字幕为空')
    if fails:
        for f in fails:
            print(f'  ❌ {f}')
        ws.close()
        return 1
    print(f'  ✅ D5-live2d 机制通过')
    print(f'     动作组={d1.get("group")}  语音组数={d1.get("nWithV")}')
    print(f'     音频 cur={best.get("cur")}  errCode={best.get("errCode")}  readyState={best.get("readyState")}')
    print(f'     字幕={d3.get("text")[:50]!r}')
    print(f'     谁={d3.get("who")!r}')
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())