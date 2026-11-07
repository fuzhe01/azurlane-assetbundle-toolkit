#!/usr/bin/env python3
"""§379 定位慢资源（审核测到「最慢单个资源 1249ms」，这是唯一有数字支撑的性能问题）。

## 背景（审核实测）
```
ticker 回调 13 个       ticker.FPS 59.88 / deltaMS 16.7
core.update 1.23ms      197 params / 471 drawables
JS 堆 298 MB            曲线表 264 模型 / 8270 组
**最慢单个资源 1249ms**  ← 唯一有硬证据的问题
```

## 判据（审核给的「做/不做」阈值）
```
· 资源耗时 > 500ms 且 属于首屏关键路径 ⇒ **值得优化**
· 资源耗时 > 500ms 但不是首屏（如某个皮肤的纹理）⇒ 属"按需加载"，可用懒加载
· JS 堆里曲线表占比 < 10% ⇒ **懒加载收益不足，不做**
· 首屏卡片渲染 > 100ms ⇒ 分段导航值得做；否则不做
```

## 本脚本输出
```
① 资源耗时 Top 10（名字 + ms + 传输字节）
② 曲线表 JSON 的实际字节数（对比 298MB 堆 ⇒ 判断懒加载收益）
③ 首屏 renderGrid 耗时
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
    if probe_guard and not probe_guard.acquire('diag_slow_resource'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    url_page = 'http://127.0.0.1:8778/gallery_v2/index.html'
    try:
        r = urllib.request.urlopen(url_page, timeout=6)
        if r.status != 200:
            raise RuntimeError(f'HTTP {r.status}')
    except Exception as e:
        print(f'✗ 服务器不可用（{e}）⇒ 先起 http.server 8778')
        return 3

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'perf_{int(time.time())}')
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
                        '--remote-debugging-port=10830', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        url_page],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10830/json'))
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
    # 等资源加载稳定
    time.sleep(4.0)

    print('\n' + '=' * 76)
    print('§379 慢资源定位（判据：>500ms 且首屏关键 ⇒ 值得优化）')
    print('=' * 76)

    # ① 资源耗时 Top 10
    r1 = ev("""(()=>{try{
      const rs=performance.getEntriesByType('resource')
        .map(e=>({n:e.name.split('/').slice(-2).join('/'),
                  ms:Math.round(e.duration),
                  kb:Math.round((e.transferSize||0)/1024),
                  t:e.initiatorType}))
        .sort((a,b)=>b.ms-a.ms).slice(0,10);
      const tot=performance.getEntriesByType('resource').length;
      const sum=performance.getEntriesByType('resource')
        .reduce((s,e)=>s+(e.duration||0),0);
      return JSON.stringify({n:tot, totalMs:Math.round(sum), top:rs});
    }catch(e){return 'ERR:'+e;}})()""", 40)
    print('\n① 资源耗时 Top 10：')
    try:
        d1 = json.loads(r1) if isinstance(r1, str) and r1.startswith('{') else {}
    except Exception:
        d1 = {}
    print(f'  资源数 {d1.get("n")}，累计 {d1.get("totalMs")} ms')
    for x in (d1.get('top') or []):
        flag = '  ← **>500ms**' if x.get('ms', 0) > 500 else ''
        print(f'   {x.get("ms"):>6} ms  {x.get("kb"):>4} KB  {x.get("t","?"):<12} {x.get("n")}{flag}')

    # ② 曲线表实际字节数（判断懒加载收益）
    print('\n② 曲线表 / 各表实际传输体积：')
    r2 = ev("""(()=>{try{
      const rs=performance.getEntriesByType('resource');
      const pick=(pat)=>{const e=rs.filter(x=>x.name.includes(pat));
        return e.length? {n:e.length, kb:Math.round(e.reduce((s,x)=>s+(x.transferSize||0),0)/1024)}:null;};
      return JSON.stringify({
        motion_curve_sets: pick('motion_curve_sets'),
        curve_nature: pick('curve_nature'),
        moc3_params: pick('moc3_params'),
        skin_voice: pick('skin_voice'),
        skin_words: pick('skin_words'),
        index: pick('index.json'),
        texture: pick('texture_'),
        moc3: pick('.moc3'),
        model3: pick('.model3.json')
      });
    }catch(e){return 'ERR:'+e;}})()""", 30)
    print(f'  {r2}')

    # ③ JS 堆
    print('\n③ JS 堆：')
    print(' ', ev("(()=>{try{return JSON.stringify({used:(performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):null),total:(performance.memory?Math.round(performance.memory.totalJSHeapSize/1048576):null)});}catch(e){return 'ERR';}})()", 25))

    # ④ 首屏卡片渲染耗时（重新跑一次 renderGrid 计时）
    print('\n④ 首屏 renderGrid 耗时（判据 >100ms 才值得做分段导航）：')
    print(' ', ev("""(()=>{try{
      if(typeof renderGrid!=='function') return JSON.stringify({err:'no-renderGrid'});
      const n0=document.querySelectorAll('.grid .card').length;
      const t0=performance.now(); renderGrid(); const dt=performance.now()-t0;
      const n1=document.querySelectorAll('.grid .card').length;
      return JSON.stringify({ms:Math.round(dt*100)/100, cardsBefore:n0, cardsAfter:n1});
    }catch(e){return 'ERR:'+e;}})()""", 60))

    # ⑤ ticker 状态（审核说必须用 ticker.FPS，不能用 rAF 采样）
    print('\n⑤ ticker 状态（用产品自报 FPS，不用 rAF 采样）：')
    print(' ', ev("(()=>{try{const a=(window.__l2ModelRef&&window.__l2ModelRef())?1:0;const t=(window.PIXI&&PIXI.Ticker&&PIXI.Ticker.shared)?PIXI.Ticker.shared:null;return JSON.stringify({fps:t?+t.FPS.toFixed(2):null,deltaMS:t?+t.deltaMS.toFixed(2):null,count:t?t.count:null,modelRef:a});}catch(e){return 'ERR:'+e;}})()", 25))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())