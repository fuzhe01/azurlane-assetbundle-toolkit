#!/usr/bin/env python3
"""§391 定位：`_curveSetOf('idle')` 是否含 ButtHeart1（决定 const 分支能否进入）。

## §390 的决定性读数
```
cur=idle, curPrio=1, qlen=2 但 qinfo 都 fin:true
ix=72（ButtHeart1 索引）
skipByCurve=**44**   constWins=**0**   natureMissing=0
raw v=**4.2167** 稳定不动（既不是 12 也不是 0）
natureOf('idle','ButtHeart1','ougen_8') = **'const'**   ← 性质表正确
truth('touch_idle11') = {ButtHeart1: 12}                ← pin 值正确
```

## 两个计数器揭示的矛盾
```
skipByCurve=44 ⇒ 让路门**走了 44 次让路分支**
constWins=0    ⇒ const 分支**一次都没走**
⇒ 既然性质表说 'const'，为什么走让路？
⇒ 唯一可能：**`_curveSet.has('ButtHeart1')` 为 false ⇒ 根本没进门**
   ⇒ 但那样 skipByCurve 也不会 +1（skip 在门内）
   ⇒ **矛盾！** 除非：44 是**播放期间**（touch_idle11 是 anim）累计的，
      而 idle 期间**根本没进门**（`_curveSet.has` 为 false）
```

## 判据
```
① `_curveSetOf('idle')` 是否含 'ButtHeart1'
   ⇒ 若 false ⇒ **motion_curve_sets.json 里 idle 没有 ButtHeart1** ⇒ 门不进门 ⇒ pin 应赢
   ⇒ 但为什么值停在 4.2167（既非 12 也非 0）？
② 检查 state pins 段是否根本没执行（`as` 为空 / `inAction` 拦截）
③ 检查 4.2167 是谁写的（曲线残留？loadParameters 复原的 saved 值）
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_curve_set_vs_as'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    # ── 先把两份产物对账（不依赖浏览器）──
    print('=' * 78)
    print('§391 产物对账：motion_curve_sets vs curve_nature（idle / ButtHeart1）')
    print('=' * 78)
    G = os.path.join(ROOT, 'Output', 'gallery_v2')
    cs = json.load(open(os.path.join(G, 'motion_curve_sets.json'), encoding='utf-8'))
    cn = json.load(open(os.path.join(G, 'curve_nature.json'), encoding='utf-8'))
    m = 'ougen_8'
    idle_curves = (cs.get(m) or {}).get('idle') or []
    print(f'  motion_curve_sets[{m}]["idle"]: {len(idle_curves)} 条参数')
    print(f'    含 ButtHeart1: {"✅ 是" if "ButtHeart1" in idle_curves else "❌ **不是**"}')
    nat = ((cn.get('models') or {}).get(m) or {}).get('idle') or {}
    print(f'  curve_nature[{m}]["idle"]["ButtHeart1"]: {nat.get("ButtHeart1")}')
    # 列出 curve_nature 里 idle 的一些 const 参数，看它们是否在 motion_curve_sets
    consts = [k for k, v in nat.items() if v == 'const'][:8]
    print(f'  curve_nature idle 的 const 参数（前 8）: {consts}')
    in_cs = [k for k in consts if k in idle_curves]
    print(f'    其中也在 motion_curve_sets 的: {len(in_cs)}/{len(consts)}  {in_cs[:5]}')

    print('\n=== 判读（产物层）===')
    if 'ButtHeart1' not in idle_curves:
        print('  ⇒ **`idle` 的曲线集里没有 ButtHeart1** ⇒ 让路门 `_curveSet.has()` 为 false')
        print('     ⇒ 门**不进入** ⇒ 应该直接 `paramExec.put(k, as[k], P_STATE)` ⇒ pin 应赢')
        print('     ⇒ 但实测 raw=4.2167 卡住 ⇒ **说明 state pins 段根本没执行**（不是门的问题）')
        print('     ⇒ 下一步查 `as`（actionStatePins）里有没有 ButtHeart1')

    # ── 浏览器侧：查 as 表 ──
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    try:
        urllib.request.urlopen(URL, timeout=6)
    except Exception as e:
        print(f'\n✗ 服务器不可用（{e}）')
        return 3

    PREF = os.path.join(ROOT, '.diag', f'as_{int(time.time())}_{os.getpid()}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=10870', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{URL}?ship={m}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:10870/json'))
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
            m2 = json.loads(ws.recv())
            if m2.get('id') == mid[0]:
                r = m2.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:160]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, URL, budget=240)
    print(f'\n[ready] ok={ok} {secs}s')
    if not ok:
        ws.close()
        return 3
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const x=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(x&&x.internalModel&&x.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.0)

    print('\n=== ① `_curveSetOf("idle")` 是否含 ButtHeart1（运行时）===')
    print(' ', ev("""(()=>{try{
      const f=window.__l2CurveSetOf;
      if(typeof f!=='function') return 'no-exit';
      const s=f('idle');
      if(!s) return JSON.stringify({null:true});
      return JSON.stringify({size:s.size, hasButtHeart1:s.has('ButtHeart1')});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ② 播 touch_idle11 后 `as` 表内容 ===')
    ev("(()=>{try{window.__l2play('touch_idle11');}catch(e){}return 1;})()", 25)
    time.sleep(2.0)
    print(' ', ev("""(()=>{try{
      const as=(window.__actionStatePinsByModel||{})['ougen_8']||{};
      const keys=Object.keys(as);
      return JSON.stringify({n:keys.length, keys:keys.slice(0,8),
        butt:(as['ButtHeart1']!==undefined)?as['ButtHeart1']:'(无此键)'});
    }catch(e){return 'ERR:'+e;}})()""", 30))

    print('\n=== ③ 等回 idle 后再看 `as` 与计数器 ===')
    dl = time.time() + 30
    cur = ''
    while time.time() < dl:
        r = ev("(()=>{try{const x=window.__l2ModelRef();const mm=x.internalModel.motionManager;"
               "return String((mm.state&&mm.state.currentGroup)||'');}catch(e){return 'ERR';}})()", 20)
        cur = str(r or '')
        if cur and cur != 'touch_idle11' and ('idle' in cur or 'main' in cur or 'home' in cur):
            break
        time.sleep(0.5)
    time.sleep(2.0)
    print(f'  cur={cur}')
    print(' ', ev("""(()=>{try{
      const as=(window.__actionStatePinsByModel||{})['ougen_8']||{};
      const c=window.__l2CoreRef();
      const ix=c.getParameterIndex('ButtHeart1');
      const raw=c._model.parameters.values;
      return JSON.stringify({
        butt:(as['ButtHeart1']!==undefined)?as['ButtHeart1']:'(无此键)',
        v:ix>=0?+raw[ix].toFixed(4):null,
        skipByCurve:window.__l2PinsSkipByCurve||0,
        constWins:window.__l2PinsConstWins||0,
        pinsSkipIdleCurve:window.__l2PinsSkipIdleCurve||0
      });
    }catch(e){return 'ERR:'+e;}})()""", 30))

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return 0


if __name__ == '__main__':
    sys.exit(main())