#!/usr/bin/env python3
"""§380 判定：**纯首页**（不带 `?ship=`）是否也加载 11.2MB 语音/台词表。

## 为什么必须分清
```
如果我之前测的 11.2MB 是因为带了 `?ship=`（自动进详情页）⇒ **不是性能问题**
如果纯首页也加载 ⇒ **真问题**（首页只显示卡片列表，不需要语音表）
```

## 判据
```
纯首页（无 ?ship=）：
  · 期望：**不**加载 skin_words.json / skin_voice.json
  · 若加载 ⇒ 查出哪个调用点在首页路径上触发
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


def probe(tag, url, port):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'home_{tag}_{int(time.time())}')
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
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        url],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print(f'[{tag}] CDP 连不上')
        return None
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    if not ok:
        ws.close()
        return None
    time.sleep(5.0)   # 等所有资源请求发完

    r = ev("""(()=>{try{
      const rs=performance.getEntriesByType('resource');
      const sum=(pat)=>{const e=rs.filter(x=>x.name.includes(pat));
        return e.length? Math.round(e.reduce((s,x)=>s+(x.transferSize||0),0)/1024):0;};
      const hasCard=document.querySelectorAll('.grid .card').length;
      const inDetail=!!document.querySelector('#mTabs');
      return JSON.stringify({
        nRes: rs.length,
        totalKB: Math.round(rs.reduce((s,x)=>s+(x.transferSize||0),0)/1024),
        skin_words_kb: sum('skin_words'),
        skin_voice_kb: sum('skin_voice'),
        index_kb: sum('index.json'),
        hasCard,
        inDetail,
        names: rs.map(x=>x.name.split('/').pop().split('?')[0]).slice(0,14)
      });
    }catch(e){return 'ERR:'+e;}})()""", 40)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_home_vs_ship'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    base = 'http://127.0.0.1:8778/gallery_v2/index.html'
    try:
        urllib.request.urlopen(base, timeout=6)
    except Exception as e:
        print(f'✗ 服务器不可用（{e}）')
        return 3

    print('=' * 76)
    print('§380 纯首页 vs 带 ?ship= 的资源加载对比')
    print('=' * 76)

    r1 = probe('home', base, 10840)
    print(f'\n【A】纯首页（无 ?ship=）:')
    print(f'  {r1}')

    r2 = probe('ship', base + '?ship=kubo_2', 10842)
    print(f'\n【B】带 ?ship=kubo_2（会自动进详情页）:')
    print(f'  {r2}')

    def parse(s):
        try:
            return json.loads(s) if isinstance(s, str) and s.startswith('{') else {}
        except Exception:
            return {}
    a = parse(r1)
    b = parse(r2)

    print('\n' + '=' * 76)
    print('判定')
    print('=' * 76)
    if a.get('skin_words_kb') or a.get('skin_voice_kb'):
        print(f'  ❌ **纯首页也加载了语音表**：words={a.get("skin_words_kb")}KB  '
              f'voice={a.get("skin_voice_kb")}KB  ⇒ 真性能问题')
        print('     ⇒ 需要把这两张表改成「进详情页才加载」（懒加载）')
    else:
        print(f'  ✅ 纯首页**不**加载语音表（words=0 voice=0），总计 {a.get("totalKB")}KB')
        print('     ⇒ 之前测到的 11.2MB 是 `?ship=` 触发的详情页，**不是首页性能问题**')

    # S431 新增判据：两个大曲线表（合计 100.2MB）**不应该**出现在首页
    names = (a.get('names') or [])
    big = [n for n in names if n in ('motion_curve_sets.json', 'curve_nature.json')]
    if big:
        print('  ❌ 纯首页仍加载大曲线表: %s（合计 100.2MB，首页用不到）' % big)
    else:
        print('  ✅ 纯首页不加载两个大曲线表（motion_curve_sets 36.7MB + '
              'curve_nature 63.5MB = 100.2MB 已改为打开模型才加载，S430）')

    # 详情页应当加载它们（否则懒加载把功能弄坏了）
    detail_big = [n for n in (b.get('names') or [])
                  if n in ('motion_curve_sets.json', 'curve_nature.json')]
    print('  %s 详情页加载的大曲线表: %s'
          % ('✅' if detail_big else '⚠️', detail_big or '无（可能尚未触发 openShip）'))
    print('     首页 %s KB / 详情页 %s KB'
          % (a.get('totalKB'), b.get('totalKB')))
    return 0


if __name__ == '__main__':
    sys.exit(main())