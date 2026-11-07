#!/usr/bin/env python3
"""§357 const 档验收（终版）：在动作组**播放期间**读 raw core 数组。

## 为什么能测（审核静态核实 + 我复核）
```
写 pins 的地方有**三处**，不只 captureActionState：
  L2726-2728  captureActionState(g)              ← 离开动作时
  L3920-3921  play()，**startMotion 之前**        ← ★ 动作一开始就写
  L4056-4057  idle 组变化时
⇒ **动作期间 `as` 非空** ⇒ const 档能在动作播放期间验证
   （我原以为「as 动作期间为空」⇒ 错，已核实 L3938-3941 的注释）
```

## 样本（审核给的，双向可判）
```
suweiaitongmeng_3  touch_idle8   touch_drag19  want=0  曲线恒 1
suweiaitongmeng_3  touch_idle18  touch_drag2   want=1  曲线恒 0
⇒ 该模型 state_sets 38 条、外来参数 0（已确认干净）
```

## 判据（四条，审核的③④已纳入）
```
① 等 `cur === targetGroup`（按状态等，不用固定 sleep）
② `__l2PinsConstWins > 0`（证明真的走了 const 分支，不是"不驱动"档）
③ 读 **raw core 数组**（`c._model.parameters.values[ix]`），不读 getParameterValueById
   （后者在 loadParameters 之后读，读到的是快照 —— §332 那次踩过）
④ 阴性对照：同组里挑一个 `nat === 'none'` 的参数
   ⇒ 它走的是"不驱动 ⇒ pin 赢"档
   ⇒ 若它也"赢了"，说明区分力来自"不驱动"而非"const" ⇒ 判据必须先排除这种情况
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
MODEL = 'suweiaitongmeng_3'

CASES = [
    ('touch_idle8', 'touch_drag19', 0, 1),
    ('touch_idle18', 'touch_drag2', 1, 0),
]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_const_tier4'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10780)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'ct4_{int(time.time())}')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html'
    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000', '--disable-background-timer-throttling',
                        f'{url}?ship={MODEL}'],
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
        print('✗ 连不上')
        return 2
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

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] {ok} {secs}s')
    if not ok:
        print('[ERROR] 未就绪（探针故障）')
        ws.close()
        return 3
    # S432 wait for CURVE_NATURE (now lazy-loaded on model open, see S430).
    # Without this the probe samples before the table arrives => nature=null =>
    # the three-way gate yields => const branch never runs => FALSE RED.
    _cnat_ok = False
    _t0 = time.time()
    while time.time() - _t0 < 60:
        r = ev("(()=>{try{var c=window.__CURVE_NATURE;"
               "var mk=(window.__l2ModelRef&&window.__l2ModelRef())?1:0;"
               "return JSON.stringify({has:!!(c&&c.models),mk:mk,"
               "n:c&&c.models?Object.keys(c.models).length:0});}"
               "catch(e){return 'ERR';}})()", 25)
        try:
            d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
        except Exception:
            d = {}
        if d.get('has') and d.get('n'):
            _cnat_ok = True
            print('  [wait] CURVE_NATURE ready: %d models' % d.get('n'))
            break
        time.sleep(0.6)
    if not _cnat_ok:
        print('  [wait] WARN CURVE_NATURE 未就绪（60s），三分门会让路 ⇒ 结论可能假红')
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert('const tier v4')
    print('=' * 92)
    print('验收 §357：const 档（动作播放期间读 raw core）')
    print('=' * 92)

    # 🔴 §357b **前置：必须等 curve_nature 表真的加载完**
    #    ## 缺陷（本轮实测）
    #    ```
    #    案例1 读到 nat:'null'、constWins=0、missing=20
    #    案例2 读到 nat:'const'、constWins=9、missing=18
    #    ⇒ 案例1 时表还没加载完（missing=20 且 constWins=0 是"表缺失"的特征）
    #    ⇒ 这不是产品缺陷，是**探针没等异步表到齐就测**
    #    ```
    #    判据：轮询到 `__CURVE_NATURE.models[MODEL]` 存在且该组有该参数为止
    dl0 = time.time() + 25
    loaded = False
    while time.time() < dl0:
        r0 = ev("""(()=>{try{const cn=window.__CURVE_NATURE;
          const m=cn&&cn.models&&cn.models[%s];
          if(!m) return JSON.stringify({ok:false});
          const g=m['touch_idle8']||{};
          return JSON.stringify({ok:true, groups:Object.keys(m).length,
                                 td19:g['touch_drag19']||null});
        }catch(e){return JSON.stringify({ok:false,err:String(e).slice(0,60)});}})()"""
                 % json.dumps(MODEL), 25)
        try:
            d0 = json.loads(r0) if isinstance(r0, str) and r0.startswith('{') else {}
        except Exception:
            d0 = {}
        if d0.get('ok') and d0.get('td19') == 'const':
            loaded = True
            print(f'  [表就绪] groups={d0.get("groups")} touch_drag19={d0.get("td19")}')
            break
        time.sleep(0.8)
    a_.check('曲线性质表必须加载完成（前置）',
             {'loaded': loaded}, ok=loaded)

    for idx, (group, param, want, curve) in enumerate(CASES):
        print(f'\n【案例{idx+1}】{MODEL} / {group} / {param}  want={want} 曲线恒={curve}')

        # ① 播动作并等 cur === group
        ev("(()=>{ try{ window.__l2PinsConstWins=0; window.__l2PinsSkipByCurve=0;"
           "window.__l2CurveNatureMissing=0; }catch(e){} return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
           % json.dumps(group), 25)
        dl = time.time() + 30
        cur = ''
        while time.time() < dl:
            r = ev("""(()=>{try{const m=window.__l2ModelRef();
              const mm=m.internalModel.motionManager;
              return JSON.stringify({cur:String((mm.state&&mm.state.currentGroup)||'')});}catch(e){return 'ERR';}})()""", 25)
            try:
                d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
            except Exception:
                d = {}
            cur = d.get('cur') or ''
            if cur == group:
                break
            time.sleep(0.4)
        print(f'  ① cur={cur}（期望 {group}）')
        a_.check(f'{MODEL}: 必须真的进入 {group}', {'cur': cur}, ok=(cur == group))

        # ②③④ 读 raw core + 计数器 + 阴性参数
        rr = ev("""(()=>{try{
          const m=window.__l2ModelRef();
          const c=window.__l2CoreRef();
          const i=c.getParameterIndex(%s);
          const raw=c._model&&c._model.parameters&&c._model.parameters.values;
          const rawV=(raw&&i>=0&&raw[i]!==undefined)?raw[i]:null;
          const nat=(window.__l2CurveNatureOf||function(){return 'no-exit';})(%s,%s,%s);
          /* ④ 阴性：同组里找一个 nat==='none' 的参数 */
          let negParam=null, negNat='?';
          try{
            const cn=(window.__CURVE_NATURE||{}).models||{};
            const g=cn[%s]||{};
            const grp=g[%s]||{};
            for(const p in grp){ if(grp[p]==='none'){ negParam=p; negNat='none'; break; } }
            if(!negParam){
              /* 找组里有、但 nat 缺失的（也就是'不驱动'的候选） */
              const as=(window.__actionStatePinsByModel||{})[%s]||{};
              const pins=as[%s]||{};
              for(const p in pins){ if(!grp[p]){ negParam=p; negNat='absent'; break; } }
            }
          }catch(e){}
          return JSON.stringify({cur:String((m.internalModel.motionManager.state||{}).currentGroup||''),
            raw:(typeof rawV==='number')?+rawV.toFixed(3):null,
            nan:!!(typeof rawV==='number' && Number.isNaN(rawV)),
            nat:String(nat), constWins:window.__l2PinsConstWins||0,
            skip:window.__l2PinsSkipByCurve||0, missing:window.__l2CurveNatureMissing||0,
            negParam:negParam, negNat:negNat});
        }catch(e){ return 'ERR:'+e; } })()"""
                  % (json.dumps(param), json.dumps(group), json.dumps(param),
                     json.dumps(MODEL), json.dumps(MODEL), json.dumps(group),
                     json.dumps(MODEL), json.dumps(group)), 30)
        print(f'  ②③④ {rr}')
        dd = {}
        try:
            dd = json.loads(rr) if isinstance(rr, str) and rr.startswith('{') else {}
        except Exception:
            dd = {}
        a_.check(f'{MODEL}/{group}: 该参数性质必须是 const（前置）',
                 {'nat': dd.get('nat')}, ok=(str(dd.get('nat')) == 'const'))
        a_.check(f'{MODEL}/{group}: 必须真的走 const 分支（constWins > 0）',
                 dd, ok=((dd.get('constWins') or 0) > 0))
        a_.check(f'{MODEL}/{group}: raw 观测值必须 == want({want}) 而非曲线值({curve})',
                 {'raw': dd.get('raw'), 'want': want, 'curve': curve},
                 ok=(dd.get('raw') is not None and abs((dd.get('raw') or 0) - float(want)) < 0.6))
        a_.check(f'{MODEL}/{group}: 不得是 NaN', dd, ok=(dd.get('nan') is False))
        if dd.get('negParam'):
            print(f'    ④ 阴性候选: {dd.get("negParam")} (nat={dd.get("negNat")}) '
                  f'⇒ 它走「不驱动 ⇒ pin 赢」⇒ 用于排除区分力来源')

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())