#!/usr/bin/env python3
"""§348d 最终修正：const 档验收必须在**离开动作组后（待机组里）**读值。

## 三层认知修正（本轮逐层纠正自己的错）
```
v1：播 touch_idle8 后**回 idle** 读值 ⇒ 观测 0 == want 0 ✅
    但我发现该参数的 `idle` 组**没有曲线** ⇒ 走的是 else 分支（第①档），**不是 const 档**
v2：改成**在动作组里**读值 ⇒ constWins=0、skip=0、missing=0（三个都是 0）
    ⇒ 诊断发现：`__actionStatePinsByModel['lafeiii_3']` 的 **nGroups=0**
v3（本条）：读 L2383 的注释才明白 ——
    ```
    `actionStatePins` 只在「**离开动作 A 的那一刻**」才填充（captureActionState）
    ⇒ **动作播放期间 `as` 必然是空的**（这是设计意图，不是缺陷）
    ```
    ⇒ 所以 const 档只能在「**离开动作后**、pin 已建立、且当时处在 const 曲线的组里」验证
```

## 正确验收序列（4 步，缺一不可）
```
① 播动作组 G（其曲线是 const 且值 ≠ want）⇒ 让 `captureActionState` 把 pin 钉进去
② 等**离开** G（cur 不是 G，且 cur 是某个组）
③ 在**当前组** C 里检查：C 对 param 的性质必须是 **const**
   ⇒ 此时 pin 应赢 ⇒ 观测 == want（而非 C 的 const 曲线值）
④ 同时 `constWins > 0` 证明真的走了 const 分支
```

## 样本要求（比 v2 更严）
```
· 动作组 G：state_sets 写了 param=want
· G 的**回落的待机组** C：curve_nature 里 param 是 **const**，且 C 的常数 ≠ want
  ⇒ 这样在 C 里能区分「pin 赢（want）」与「让够（C 的常数）」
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def curve_const(model, group, param):
    fp = os.path.join(ROOT, 'Output', 'Live2D', model, 'motion', f'{group}.motion3.json')
    if not os.path.isfile(fp):
        return None
    try:
        d = json.load(open(fp, encoding='utf-8'))
    except Exception:
        return None
    for c in (d.get('Curves') or []):
        if isinstance(c, dict) and c.get('Id') == param:
            seg = c.get('Segments') or []
            if len(seg) >= 2:
                return seg[1]
    return None


def find_samples(limit=6):
    """筛「动作组写值 + 该组曲线 const + 曲线值 ≠ want」的样本。"""
    cn = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'curve_nature.json'), encoding='utf-8'))
    mc = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'motion_chain.json'), encoding='utf-8'))
    out = []
    for model, groups in (cn.get('models') or {}).items():
        ss = ((mc.get('models') or {}).get(model) or {}).get('state_sets') or {}
        for g, pins in ss.items():
            gg = groups.get(g)
            if not gg:
                continue
            for p, want in pins.items():
                if gg.get(p) != 'const':
                    continue
                cv = curve_const(model, g, p)
                if cv is None:
                    continue
                try:
                    if abs(float(cv) - float(want)) < 0.5:
                        continue
                except Exception:
                    continue
                out.append({'model': model, 'group': g, 'param': p, 'want': want, 'curve': cv})
    out.sort(key=lambda r: -abs(float(r['want']) - float(r['curve'])))
    return out[:limit]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_const_tier3'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10730)
    ap.add_argument('--max', type=int, default=2)
    a = ap.parse_args()

    cands = find_samples()
    print(f'筛到样本：**{len(cands)}** 条（动作组 const + 曲线值 ≠ want）')
    for c in cands:
        print('  %-20s %-14s %-14s want=%-4s curve=%s'
              % (c['model'], c['group'], c['param'], c['want'], c['curve']))
    if not cands:
        return 2

    a_ = Assert('const tier v3')
    print('\n' + '=' * 92)
    print('验收 §348d：const 档 pin 赢（在**离开动作后**的待机组里读值）')
    print('=' * 92)

    for idx, case in enumerate(cands[:a.max]):
        model, group, param = case['model'], case['group'], case['param']
        want, curve = case['want'], case['curve']
        print(f'\n【案例{idx+1}】{model} / {group} / {param}  want={want} 曲线={curve}')

        import chrome_tree
        import websocket
        import paths as P
        import cdp_wait

        port = a.port + idx * 2
        PREF = os.path.join(ROOT, '.diag', f'ct3_{int(time.time())}_{port}')
        os.makedirs(PREF, exist_ok=True)
        pe = PREF.replace('\\', '\\\\')
        kill = "$ErrorActionPreference='SilentlyContinue';" \
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
               f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)

        url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
        chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                            f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                            f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                            '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                            '--window-size=1400,1000', '--disable-background-timer-throttling',
                            f'{url}?ship={model}'],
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
            a_.check(f'{model} 必须能起', {}, ok=False)
            continue
        mid = [0]

        def ev(expr, t=150):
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
                        return '__EXC:' + str(det.get('description') or '')[:180]
                    return r.get('result', {}).get('value')
            return None

        ok2, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
        if not ok2:
            a_.check(f'{model} 页面必须就绪', {}, ok=False)
            ws.close()
            continue
        for _ in range(70):
            time.sleep(0.8)
            if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
                  "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
                break
        time.sleep(3.5)

        # ① 播动作组，让 captureActionState 钉进 pin
        ev("(()=>{try{window.__l2play(%s);}catch(e){}return 1;})()" % json.dumps(group), 25)
        time.sleep(2.0)
        # ② 等离开该组
        dl = time.time() + 35
        cur = ''
        while time.time() < dl:
            r = ev("""(()=>{try{const m=window.__l2ModelRef();
              const mm=m.internalModel.motionManager;
              return JSON.stringify({cur:String((mm.state&&mm.state.currentGroup)||''),
                                    prio:(mm.state&&mm.state.currentPriority)||0});}catch(e){return 'ERR';}})()""", 25)
            try:
                d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
            except Exception:
                d = {}
            cur = d.get('cur') or ''
            if cur and cur != group and ('idle' in cur or 'main' in cur or 'home' in cur):
                break
            time.sleep(0.8)
        print(f'  ② 已离开动作组，cur={cur}')

        # ③ ④ 在当前组读值 + 计数器
        ev("(()=>{try{window.__l2PinsConstWins=0;window.__l2PinsSkipByCurve=0;"
           "window.__l2CurveNatureMissing=0;}catch(e){}return 1;})()", 20)
        time.sleep(1.5)
        rr = ev("""(()=>{try{
          const m=window.__l2ModelRef(); const mm=m.internalModel.motionManager;
          const cur=String((mm.state&&mm.state.currentGroup)||'');
          const c=window.__l2CoreRef(); const i=c.getParameterIndex(%s);
          const raw=c._model&&c._model.parameters&&c._model.parameters.values;
          const rawV=(raw&&i>=0&&raw[i]!==undefined)?raw[i]:null;
          const nat=(window.__l2CurveNatureOf||function(){return 'no-exit';})(cur,%s,%s);
          const as=(window.__actionStatePinsByModel||{})[%s]||{};
          const pins=Object.keys(as).length;
          return JSON.stringify({cur:cur, nat:String(nat),
            raw:(typeof rawV==='number')?+rawV.toFixed(3):null,
            nan:!!(typeof rawV==='number' && Number.isNaN(rawV)),
            constWins:window.__l2PinsConstWins||0,
            skip:window.__l2PinsSkipByCurve||0,
            missing:window.__l2CurveNatureMissing||0,
            asGroups:pins});
        }catch(e){return 'ERR:'+e;}})()"""
                  % (json.dumps(param), json.dumps(param), json.dumps(model), json.dumps(model)), 30)
        print(f'  ③④ 读数: {rr}')
        dd = {}
        try:
            dd = json.loads(rr) if isinstance(rr, str) and rr.startswith('{') else {}
        except Exception:
            dd = {}
        # 只有当当前组真的是 const 时才判 pin 赢
        if str(dd.get('nat')) == 'const':
            a_.check(f'{model}: 当前组 {dd.get("cur")} 是 const ⇒ 必须走 const 分支',
                     dd, ok=((dd.get('constWins') or 0) > 0))
            a_.check(f'{model}: 观测值必须 == want({want})（const 曲线在场也要 pin 赢）',
                     dd, ok=(dd.get('raw') is not None and abs((dd.get('raw') or 0) - float(want)) < 0.6))
        else:
            print(f'  ⚠️ 当前组不是 const（nat={dd.get("nat")}）⇒ 本案例无法验 const 档，跳过判据')
        a_.check(f'{model}: 不得是 NaN', dd, ok=(dd.get('nan') is False))

        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())