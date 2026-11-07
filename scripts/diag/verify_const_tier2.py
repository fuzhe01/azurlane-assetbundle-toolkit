#!/usr/bin/env python3
"""§348b 修正 const 档验收：必须在 **const 曲线正在驱动** 的组里读值。

## 我第一版测错了（本轮实测抓到）
```
案例1 suweiaitongmeng_3/touch_idle8/touch_drag19  want=0 曲线=1  ⇒ 观测 0 ✅
  但真相：`touch_drag19` 在 **idle 组根本没有曲线**（只出现在 idle7-11/touch_idle6-9/touch_drag5）
  ⇒ 回 idle 后走的是 `else` 分支（**曲线不驱动 ⇒ pin 赢**）
  ⇒ 它验证的是「第①档」，**不是 const 档**
案例2 lafeiii_3/touch_drag3/touch_drag1  want=1 曲线=0  ⇒ 观测 0 ❌
  真相：`touch_drag1` 在 lafeiii_3 的 **所有组都是 const**
  ⇒ 该样本本身是对的，但我在**回 idle 之后**读值
  ⇒ 而 idle 里 touch_drag1 也是 const 0 ⇒ 究竟谁赢要看当时 state pin 是否还在
```

**⇒ 教训：验证「某档位的行为」时，必须确认**该档位真的被走到**，
   否则验的是别的档位（我的 `__l2PinsSkipByCurve`/`__l2PinsConstWins` 计数器就是为了区分这个而加的，
   但我在这个脚本里忘了读它们）。**

## 正确判据（三段）
```
① 播动作组（该组曲线是 const 且值 ≠ want）⇒ 读值 ⇒ 应为 want（pin 赢）
② 同时读 `__l2PinsConstWins > 0` ⇒ 证明**真的走了 const 分支**（而不是 else 分支）
③ 阴性对照：播一个「曲线不是 const」或「曲线不驱动」的组 ⇒ constWins 不该增加
```

## 样本选择（本轮重新筛）
```
必须：该组在 curve_nature 里是 **const**，且曲线值 ≠ state_sets 目标值
      ⇒ 才能区分「pin 赢」与「让路」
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


def find_samples():
    """从产物里筛「该组曲线 const + 曲线值 ≠ 目标值」的样本。"""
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
                # 读该组该曲线的常数
                fp = os.path.join(ROOT, 'Output', 'Live2D', model, 'motion', f'{g}.motion3.json')
                if not os.path.isfile(fp):
                    continue
                try:
                    d = json.load(open(fp, encoding='utf-8'))
                except Exception:
                    continue
                cv = None
                for c in (d.get('Curves') or []):
                    if isinstance(c, dict) and c.get('Id') == p:
                        seg = c.get('Segments') or []
                        if len(seg) >= 2:
                            cv = seg[1]
                        break
                if cv is None:
                    continue
                try:
                    if abs(float(cv) - float(want)) < 0.4:
                        continue      # 同值 ⇒ 无区分力
                except Exception:
                    continue
                out.append({'model': model, 'group': g, 'param': p,
                            'want': want, 'curve': cv})
    # 优先选 want 与 curve 差距大的
    out.sort(key=lambda r: -abs(float(r['want']) - float(r['curve'])))
    return out


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_const_tier2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10710)
    ap.add_argument('--max', type=int, default=3)
    a = ap.parse_args()

    cands = find_samples()
    print(f'全库筛到「该组 const + 曲线值 ≠ 目标值」样本：**{len(cands)} 条**')
    for c in cands[:8]:
        print('  %-22s %-16s %-14s want=%-5s curve=%s'
              % (c['model'], c['group'], c['param'], c['want'], c['curve']))
    if not cands:
        print('✗ 没有可区分样本 ⇒ 无法验 const 档')
        return 2

    a_ = Assert('const tier v2')
    print('\n' + '=' * 92)
    print('验收 §348b：const 档必须 pin 赢（且必须真的走 const 分支）')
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
        PREF = os.path.join(ROOT, '.diag', f'ct2_{int(time.time())}_{port}')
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

        # 清计数器 → 播目标组 → **在动作组里读值**（不回 idle！）
        ev("(()=>{ try{ window.__l2PinsConstWins=0; window.__l2PinsSkipByCurve=0;"
           "window.__l2CurveNatureMissing=0; }catch(e){} return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(group), 25)
        time.sleep(2.5)   # ★ 在动作组里读，不回 idle

        rr = ev("""(()=>{ try{
          const m=window.__l2ModelRef();
          const mm=m.internalModel.motionManager;
          const c=window.__l2CoreRef();
          const i=c.getParameterIndex(%s);
          const raw=c._model&&c._model.parameters&&c._model.parameters.values;
          const rawV=(raw&&i>=0&&raw[i]!==undefined)?raw[i]:null;
          return JSON.stringify({
            cur:String((mm.state&&mm.state.currentGroup)||''),
            raw:(typeof rawV==='number')?+rawV.toFixed(3):null,
            nan:!!(typeof rawV==='number' && Number.isNaN(rawV)),
            constWins:window.__l2PinsConstWins||0,
            skip:window.__l2PinsSkipByCurve||0,
            missing:window.__l2CurveNatureMissing||0
          });
        }catch(e){ return 'ERR:'+e; } })()""" % json.dumps(param), 30)
        print(f'  读数: {rr}')
        dd = {}
        try:
            dd = json.loads(rr) if isinstance(rr, str) and rr.startswith('{') else {}
        except Exception:
            dd = {}
        a_.check(f'{model}: 必须真的走 const 分支（constWins > 0）',
                 dd, ok=((dd.get('constWins') or 0) > 0))
        a_.check(f'{model}: 观测值必须 == want({want}) 而非曲线值({curve})',
                 dd, ok=(dd.get('raw') is not None and abs((dd.get('raw') or 0) - float(want)) < 0.5))
        a_.check(f'{model}: 不得是 NaN', dd, ok=(dd.get('nan') is False))

        ws.close()
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    a_.finish()
    return 0


if __name__ == '__main__':
    sys.exit(main())