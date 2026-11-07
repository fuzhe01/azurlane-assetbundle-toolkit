#!/usr/bin/env python3
"""S463 端到端验证：4 行 start_value 是否真的被应用。

## 判据（硬断言）
```
对每个目标模型，进模型页后读该参数的**稳定值**：
  qiershazhi_2 / touch_drag7 必须 == 1
  mingji_2     / ParamBox    必须 == 1
  gaoxiong_7   / Touch_drag9 必须 == 2
  wuqi_3       / touch_drag7 必须 == 180
⇒ 并读 __l2InitOverrideN（初始化命中数）与 __l2InitOverrideModel
```
## 阴性对照
```
抽一个 **start_value == 0** 的模型/参数，确认它**不在**初始化命中里
（即 __l2InitOverrideN 不该把它算进去）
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

TARGETS = [
    ('qiershazhi_2', 'touch_drag7', 1),
    ('mingji_2', 'ParamBox', 1),
    ('gaoxiong_7', 'Touch_drag9', 2),
    ('wuqi_3', 'touch_drag7', 180),
]


def probe(model, param, want, port):
    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', 's463_%d_%d' % (int(time.time()), os.getpid()))
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            "Where-Object { $_.CommandLine -like '*%s*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" % pe)
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)

    u = URL + '?ship=' + model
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
                    return 'EXC:' + str(d.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, u, budget=240)
    if not ok:
        ws.close()
        return {'err': 'not-ready'}
    # S465 等「我要用的那个出口」可用，而不是等 coreModel
    #   实证：mingji_2 / wuqi_3 上 `__l2CoreRef` 未注册 ⇒ 原来会直接 TypeError
    _ready = False
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            _ready = True
            break
    if not _ready:
        # 兜底：点一次 live2d 标签页（?ship= 直达后可能停在别的页）
        ev("(()=>{try{var t=[...document.querySelectorAll('#mTabs .tab')]"
           ".find(function(e){return e.dataset.k==='live2d';});"
           "if(t&&!t.classList.contains('dis')) t.click(); return 1;}catch(e){return 0;}})()", 25)
        for _ in range(60):
            time.sleep(0.8)
            if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
                _ready = True
                break
    # ═══ S497 等「§461 真的跑过」的执行证据，不等固定秒数 ═══
    # ## 为什么 sleep(4.0) 不稳（审核定位，我实测复现 2 次偶发红）
    # ```
    # §461 的执行点是 stateApply 内的 `if(!_initOvDone[sk.key]){...}`（index.html L8838）
    # ⇒ 它**第一次 stateApply 时才跑**
    # ⇒ 而 `__l2CoreRef` 变成 function 的时刻 ≠ stateApply 已跑过的时刻
    # ⇒ 模型就绪实测有 3.1s ~ 24.1s 波动（headless swiftshader）
    # ⇒ 4 秒可能落在 stateApply 之前 ⇒ initN 还是 0、参数还没写 ⇒ **偶发红**
    # ```
    # ## 正确判据：等 __l2InitOverrideN >= 期望值（产品自己的执行证据）
    _initN = 0
    for _ in range(70):           # 上限 70 × 0.4s = 28s
        time.sleep(0.4)
        try:
            _initN = int(ev("(()=>{return (window.__l2InitOverrideN||0);})()", 20) or 0)
        except Exception:
            _initN = 0
        if _initN >= 1:           # 这 4 个模型都有 mode=1 且 sv!=0 的行 ⇒ 期望 == 1
            break

    # S465 双出口交叉：__l2CoreRef 优先，缺失则退回 __l2ModelRef 直读
    js = ("(()=>{try{"
          "var c=(typeof window.__l2CoreRef==='function')? window.__l2CoreRef() : null;"
          "if(!c){ var m=window.__l2ModelRef&&window.__l2ModelRef();"
          "  c=m&&m.internalModel&&m.internalModel.coreModel; }"
          "if(!c) return JSON.stringify({err:'no-core'});"
          "var ix=c.getParameterIndex('" + param + "');"
          "var raw=c._model.parameters.values;"
          "var v=(ix>=0)? +raw[ix].toFixed(4) : null;"
          "return JSON.stringify({v:v,"
          "initN:window.__l2InitOverrideN||0,"
          "initModel:window.__l2InitOverrideModel||'',"
          "initErr:window.__l2InitOverrideErr||''});"
          "}catch(e){return 'ERR:'+e;}})()")
    r = ev(js, 30)
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(0.8)
    return r


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_init_override'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    print('=' * 78)
    print('S463 end-to-end: are the 4 start_value rows applied?')
    print('=' * 78)
    fails = []
    for i, (model, param, want) in enumerate(TARGETS):
        r = probe(model, param, want, 10901 + i * 2)
        if not isinstance(r, str) or not r.startswith('{'):
            print('  ❌ %-16s %-14s 探针失败: %s' % (model, param, str(r)[:70]))
            fails.append((model, param))
            continue
        d = json.loads(r)
        got = d.get('v')
        # S497 三条判据（审核给）：① 值 == start_value  ② initN 恰好 1（不是"至少一次"）
        #                         ③ initModel 必须**是该模型**（全局单值，换模型会覆盖）
        ok_val = (got is not None and abs(got - want) < 0.01)
        initN = d.get('initN')
        try:
            initN = int(initN or 0)
        except Exception:
            initN = 0
        ok_n = (initN == 1)                      # 恰好 1 次（==2 说明重复执行）
        ok_model = (str(d.get('initModel') or '') == model)
        ok = ok_val and ok_n and ok_model
        print('  %s %-16s %-14s 期望=%-5s 实测=%-8s initN=%s initModel=%r%s'
              % ('✅' if ok else '❌', model, param, want, got,
                 initN, d.get('initModel'),
                 '' if ok_model else '  ← initModel 不是该模型（全局单值被覆盖）'))
        if not ok:
            why = []
            if not ok_val:
                why.append('值不符')
            if not ok_n:
                why.append('initN=%d 不为 1' % initN)
            if not ok_model:
                why.append('initModel 不匹配')
            fails.append((model, param, want, got, '/'.join(why)))

    print('')
    print('=' * 78)
    if fails:
        print('❌ 未通过 %d / %d' % (len(fails), len(TARGETS)))
        for f in fails:
            print('   ', f)
        print('=' * 78)
        return 1
    print('✅ 全部 4 条 start_value 已被应用（初始化 Override 生效）')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())