#!/usr/bin/env python3
"""S512 A/B 实验：分离「③ 的残留」与「④ 自身问题」。

## 为什么不再猜机制
```
我连续三版守卫都错：
  v1 判 _g != a.on ⇒ 立刻 break
  v2 加「先确认在播」⇒ currentGroup 一直 'idle' ⇒ 空转 15s ⇒ 4次全红
  v3 删除守卫 ⇒ 回到 2绿2红
⇒ "前条 clip 未播完"假设**已被证据否定**（③ 结束时 currentGroup=idle）
⇒ 必须用**受控实验**分离变量，不能继续猜
```

## A/B 设计（唯一变量 = 播 touch_idle24 之前的状态）
```
A 组（对比组）：进页面 → 等就绪 → 直接播 touch_idle24   （= probe_835，已知能到 0）
B 组（问题组）：进页面 → 等就绪 → 播 touch_idle11 → 等 settle → 播 touch_idle24
              （= verify_heart 的路径）
C 组（清场组）：进页面 → 等就绪 → 播 touch_idle11 → 等 settle
                              → **播 idle 清场 3s** → 播 touch_idle24
⇒ 每组跑 3 次，比**通过率**
   · A 与 B 都稳 ⇒ 问题在别处
   · A 稳 / B 不稳 / C 稳 ⇒ **③ 留下了残留，且 idle 清场能清掉**
   · A 稳 / B 不稳 / C 不稳 ⇒ 残留无法用 idle 清除（要查是什么）
```

## 关键：记录「播 touch_idle24 那一刻」的全部状态
```
cur（当前组）/ v（参数值）/ pin（state_sets）/ cw（constWins）
⇒ 若 B 组开播时 v 已不是 12（例如 12 但 cur 已 idle）⇒ 起点不同
⇒ 这能解释 10.7499 的来源（不是曲线终点，是**混合结果**）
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
MODEL = 'ougen_8'
PARAM = 'ButtHeart1'
ON = 'touch_idle11'
OFF = 'touch_idle24'

READ = ("(()=>{try{var c=window.__l2CoreRef();"
        "var pi=c.getParameterIndex(" + json.dumps(PARAM) + ");"
        "var m=window.__l2ModelRef();"
        "var mgr=m&&m.internalModel&&m.internalModel.motionManager;"
        "var st=(mgr&&mgr.state)||{};"
        "var p=(window.__pinsOf&&window.__pinsOf())||{};"
        "return JSON.stringify({"
        "v:(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null,"
        "g:String(st.currentGroup||''),"
        "pin:(p[" + json.dumps(PARAM) + "]!==undefined)?+p[" + json.dumps(PARAM) + "]:null,"
        "cw:window.__l2PinsConstWins||0});}catch(e){return 'ERR:'+e;}})()")


def run_group(port, group):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag',
                        's512_%s_%d_%d' % (group, int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)
    time.sleep(0.8)

    u = URL + '?ship=' + MODEL
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                        '--user-data-dir=%s' % PREF, '--no-first-run',
                        '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling', u],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        return {'err': 'CDP'}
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
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    def snap():
        r = ev(READ, 25)
        try:
            return json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            return {}

    def play(name):
        ev("(()=>{try{window.__l2play(" + json.dumps(name) + ");}catch(e){}return 1;})()", 25)

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    if not ok:
        ws.close()
        return {'err': 'not-ready'}
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(5.0)

    out = {'group': group}

    # 依组别执行前置
    if group in ('B', 'C'):
        play(ON)
        # 等 settle（连续 3 次值不变）
        prev = None
        same = 0
        t0 = time.time()
        while time.time() - t0 < 20:
            s = snap()
            v = s.get('v')
            if prev is not None and v is not None and abs(v - prev) < 0.05:
                same += 1
                if same >= 3:
                    break
            else:
                same = 0
            prev = v
            time.sleep(0.3)
        out['after_on'] = snap()
    if group == 'C':
        play('idle')
        time.sleep(3.0)
        out['after_clear'] = snap()

    # 关键：播 OFF 那一刻的状态
    out['at_off_start'] = snap()

    play(OFF)
    # 密集采样 15s
    trace = []
    t1 = time.time()
    while time.time() - t1 < 15.0:
        s = snap()
        trace.append({'t': round(time.time() - t1, 2),
                      'v': s.get('v'), 'g': s.get('g')})
        time.sleep(0.25)

    final = trace[-1]['v'] if trace else None
    reached = (final is not None and abs(final) <= 0.05)
    out['final'] = final
    out['reached'] = reached
    out['trace_tail'] = trace[-10:]
    # 找峰值与最后一次变化
    vals = [x['v'] for x in trace if x['v'] is not None]
    out['peak'] = max(vals) if vals else None
    lastchg = None
    prev = None
    for x in trace:
        if x['v'] is not None and prev is not None and abs(x['v'] - prev) > 0.01:
            lastchg = x['t']
        prev = x['v'] if x['v'] is not None else prev
    out['last_change_t'] = lastchg

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=0x08000000)
    time.sleep(0.6)
    return out


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ab_step15'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print('=' * 88)
    print('S512 A/B/C 分离实验（每组 2 次，比通过率）')
    print('=' * 88)
    results = {}
    port = 10970
    for group in ('A', 'B', 'C'):
        results[group] = []
        for i in range(2):
            r = run_group(port, group)
            port += 2
            results[group].append(r)
            print('\n--- %s 第%d次 ---' % (group, i + 1))
            if 'err' in r:
                print('  err: %s' % r['err'])
                continue
            for k in ('after_on', 'after_clear', 'at_off_start'):
                if k in r:
                    print('  %-14s %s' % (k, json.dumps(r[k], ensure_ascii=False)))
            print('  峰值=%s 最终=%s 到达=%s 最后变化=%ss'
                  % (r.get('peak'), r.get('final'), r.get('reached'),
                     r.get('last_change_t')))
            print('  末10: %s' % json.dumps(r.get('trace_tail')[-5:], ensure_ascii=False))

    print('')
    print('=' * 88)
    print('汇总（通过率）')
    print('=' * 88)
    for g in ('A', 'B', 'C'):
        okn = sum(1 for r in results[g] if r.get('reached'))
        print('  %s 组: %d / %d 到达 0' % (g, okn, len(results[g])))
    print('')
    print('⇒ 判读：')
    print('  A(直接播)=基准；B(先播 touch_idle11)=verify_heart 路径；C(B+idle清场)')
    a = sum(1 for r in results['A'] if r.get('reached'))
    b = sum(1 for r in results['B'] if r.get('reached'))
    c = sum(1 for r in results['C'] if r.get('reached'))
    if a == 2 and b < 2 and c == 2:
        print('  ⇒ **③ 留下残留，且 idle 清场能清掉** ⇒ 修法 = 播 OFF 前加 idle 清场')
    elif a == 2 and b < 2 and c < 2:
        print('  ⇒ 残留无法用 idle 清除 ⇒ 要查是 pin/曲线/物理哪一层留下的')
    elif a < 2:
        print('  ⇒ **A 组也不稳** ⇒ 与前置无关，是 ④ 自身（或测法）的问题')
    else:
        print('  ⇒ A/B 都稳 ⇒ 问题在别处（可能是我原来的 ③ 等待时序）')
    print('=' * 88)
    return 0


if __name__ == '__main__':
    sys.exit(main())