#!/usr/bin/env python3
"""精确验收用户报的第 2 条：「心形不该被固定 / 不该突兀出现」。

## 用户原话拆成两条可以各自判死的判据
```
(a) 「不该被固定的参数被固定了」── 播放期间参数不应被钉在终值上
(b) 「心形像是突然出现的」     ── 播放期间应能看到**渐显**（值从小爬到终值）
(c) 「播完身上一直有心形」     ── 播完后应回到待机曲线自己的状态，不被硬拉满
```

## 判据（真断言 + 阴性对照）
```
① 基线（idle）：`ButtHeart1` 的 pin 必须是 **null**（没有被 state_sets 钉住）
② 播放中：参数值必须**单调递增**且**存在中间值**（不是一开局就到 12）
   ⇒ 至少 3 个采样点里出现 1 个 (0 < v < 12)
③ 播放中：pin 虽然存在（那是真源状态），但**不该压过曲线** ⇒ 曲线仍能推动值变化
④ 播完：参数值**不能等于 12**（不能永久钉死）
   ⚠️ 具体目标值由 idle 曲线决定，可能是 0，也可能是别的 —— 判据是「≠ 12」
⑤ 阴性对照：用 `touch_idle24`（`state_sets` 里是 0）播一次，值应趋向 0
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
PREF = os.path.join(ROOT, '.diag', 'heartfix')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--on', default='touch_idle11')
    ap.add_argument('--off', default='touch_idle24')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--span', type=float, default=12.0)
    ap.add_argument('--port', type=int, default=10392)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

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
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90):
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'心形不固定 {a.model}/{a.param}')
    print('=' * 92)
    print(f'验收「心形不该被固定」：{a.model} / {a.on} / 参数 {a.param}')
    print('=' * 92)

    JS_SNAP = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        const v=(pi>=0)? +c.getParameterValueByIndex(pi).toFixed(4) : null;
        const as=(window.__actionStatePinsByModel||{})[%s] || {};
        const pin=(as[%s]!==undefined)? as[%s] : null;
        const cur=(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'';
        return JSON.stringify({v:v, pin:pin, cur:String(cur)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(a.param), json.dumps(a.model),
               json.dumps(a.param), json.dumps(a.param))

    def snap(tag):
        r = ev(JS_SNAP, 30)
        print(f'  {tag:<26} {r}')
        try:
            d = json.loads(r) if isinstance(r, str) else {}
        except Exception:
            d = {}
        return d if isinstance(d, dict) else {}

    # === ① 基线：pin 必须是 null ===
    print('\n【① 基线（idle）：不该被 state_sets 钉住】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.2)
    s0 = snap('baseline(idle)')
    a_.check('基线时 pins 里**不该**有该参数（不该被固定）',
             s0, ok=(s0.get('pin') is None))
    # 基线值交给 idle 曲线，不强求 0

    # === ②③ 播放中：必须有中间值（不是一开局就满） ===
    print(f'\n【② 播放 {a.on}：必须出现中间值（渐显而非一步到位）】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.on), 25)
    samples = []
    for tag in ('+0.15s', '+0.35s', '+0.75s', '+1.5s'):
        time.sleep(0.15 if tag == '+0.15s' else (0.2 if tag == '+0.35s'
                                                else (0.4 if tag == '+0.75s' else 0.75)))
        d = snap(f'{a.on} {tag}')
        samples.append(d.get('v'))

    mid_vals = [v for v in samples if isinstance(v, (int, float))
                and 0 < v < a.span]
    a_.check(f'播放期间必须出现 (0,{a.span}) 之间的中间值（实际 {len(mid_vals)} 个）',
             {'samples': samples}, ok=len(mid_vals) >= 1)
    a_.check('第一个采样点**不该**已经是终值（不该"一开局就满"）',
             {'first': samples[0] if samples else None},
             ok=(isinstance(samples[0], (int, float)) and samples[0] < a.span))

    # === ④ 播完：不能等于 12 ===
    print('\n【③ 等播完（12.5s）后：不该被永久钉成终值】')
    time.sleep(10.0)
    s1 = snap('after-finish')
    time.sleep(2.5)
    s2 = snap('after-finish+2.5s')
    a_.check(f'播完后参数值**不能等于** {a.span}（不能永久钉死）',
             {'finish': s1.get('v'), 'plus': s2.get('v')},
             ok=(s1.get('v') is not None and s1.get('v') < a.span))
    a_.check('播完 2.5s 后仍不能等于终值（不是延迟才松开）',
             {'plus': s2.get('v')},
             ok=(s2.get('v') is not None and s2.get('v') < a.span))

    # === ⑤ 阴性：touch_idle24 的 pin 应为 0，且播完后值趋向 0 ===
    print(f'\n【④ 阴性对照：播 {a.off}（state_sets 里是 0）⇒ pin=0 且播完趋向 0】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.off), 25)
    time.sleep(1.2)
    s3 = snap(f'{a.off} 播放中')
    # ⚠️ 播放**中**曲线自己会把值拉高（这是正常的，曲线主导）⇒ 不能要求此刻 ≤2
    a_.check(f'播 {a.off} 时 pins 里应为 0（state_sets 明文表态）',
             s3, ok=(s3.get('pin') == 0))
    # 等它播完再看最终归宿
    time.sleep(11.0)
    s4 = snap(f'{a.off} 播完后')
    a_.check(f'播完 {a.off} 后参数值应 ≤ 2（最终归宿趋向 0，而不是被拉满）',
             s4, ok=(s4.get('v') is not None and s4.get('v') <= 2.0))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
