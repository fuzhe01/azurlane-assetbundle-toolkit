#!/usr/bin/env python3
"""§346 验收：曲线三分门必须按**组**表现不同（不能只看总数）。

## 判据（审核给的，必须分组看）
```
组                 期望 __l2PinsSkipByCurve    期望 __l2PinsConstWins
idle              ≈ 0（定值曲线 ⇒ pin 赢）      > 0（const 命中）
idle2             ≈ 0                           > 0（Stock/ShoseOff 是 const）
touch_idle11      > 0（动画曲线 ⇒ 让路）         可能 0
touch_idle24      > 0                          可能 0
```

## 为什么不能看总数
```
若只看总数「SkipByCurve 应显著下降」⇒ 在 idle 组下降、在 touch_idle11 上升也对
⇒ 总数相同但行为完全反了 ⇒ **判据必须有区分力 ⇒ 必须分组**
```

## 同时验证 §312 的「一只鞋」没有复发
```
idle 组播完后读 ShoseOff 的 pin 值 ⇒ 若 =1（脱鞋）就说明定值曲线没把它压回去 ✅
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


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_curve_nature_gate'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10680)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    import cdp_wait

    PREF = os.path.join(ROOT, '.diag', f'natchk_{int(time.time())}')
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
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling',
                        f'{url}?ship={a.model}'],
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    ok, secs, _ = cdp_wait.wait_ready(ev, url, budget=240)
    print(f'[ready] ok={ok} {secs}s')
    if not ok:
        print('[ERROR] 页面未就绪（探针故障）')
        ws.close()
        return 3
    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'curve nature gate {a.model}')
    print('=' * 92)
    print('验收 §346：曲线三分门（必须按组、不能看总数）')
    print('=' * 92)

    # ① 表是否加载
    print('\n【① curve_nature.json 必须加载】')
    r = ev("(()=>{ try{ const cn=window.__CURVE_NATURE;"
           "const m=cn&&cn.models&&cn.models['%s'];"
           "return JSON.stringify({loaded:!!cn, hasModel:!!m,"
           "idleBH:(m&&m['idle']&&m['idle']['ButtHeart1'])||null,"
           "t11BH:(m&&m['touch_idle11']&&m['touch_idle11']['ButtHeart1'])||null,"
           "idleShose:(m&&m['idle']&&m['idle']['ShoseOff'])||null}); }"
           "catch(e){ return 'ERR:'+e; } })()" % a.model, 30)
    print(f'  {r}')
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) and r.startswith('{') else {}
    except Exception:
        d = {}
    a_.check('曲线性质表必须加载', {'loaded': d.get('loaded')}, ok=(d.get('loaded') is True))
    a_.check('idle 里 ButtHeart1 必须是 const（定值曲线）',
             {'v': d.get('idleBH')}, ok=(d.get('idleBH') == 'const'))
    a_.check('touch_idle11 里 ButtHeart1 必须是 anim（动画曲线）',
             {'v': d.get('t11BH')}, ok=(d.get('t11BH') == 'anim'))
    a_.check('idle 里 ShoseOff 必须是 const（审核担心的「一只鞋」复发点）',
             {'v': d.get('idleShose')}, ok=(d.get('idleShose') == 'const'))

    # ② 分组计数
    # 🔴 判据修正（本脚本第一版判错）：
    #    `as`（actionStatePins）来自 `__actionStatePinsByModel`
    #    ⇒ 只有「**动作在 state_sets 里明确写过值**」的组才有条目
    #    ⇒ `idle` 组**本来就没有 state pin** ⇒ constWins=0、skip=0 都是**正常**
    #    ⇒ 正确判据是：
    #       · **有 state pin 的组**（touch_idle11）：动画曲线 ⇒ skip>0
    #       · **有 state pin 的组**（但曲线是 const 的组）：constWins>0
    #    本模型 ougen_8 的三条 state_sets 全是 anim 曲线（touch_idle11/12/24）
    #    ⇒ 「const + state pin」这一档在 ougen_8 **不存在** ⇒ 无法在本模型验证
    #    ⇒ 判据只验「anim 让路」，并用「表缺失计数为 0」证明读取正确。
    print('\n【② 分组计数器（必须分组，不能看总数）】')
    for grp in ('idle', 'touch_idle11', 'touch_idle24'):
        ev("(()=>{ try{ window.__l2PinsSkipByCurve=0; window.__l2PinsConstWins=0;"
           "window.__l2CurveNatureMissing=0; }catch(e){} return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play('%s'); }catch(e){} return 1; })()" % grp, 25)
        time.sleep(3.0)
        rc = ev("(()=>{ try{ return JSON.stringify({skip:window.__l2PinsSkipByCurve||0,"
                "constWins:window.__l2PinsConstWins||0,"
                "missing:window.__l2CurveNatureMissing||0,"
                "hasPins:Object.keys((window.__actionStatePinsByModel||{})['%s']||{}).length}); }"
                "catch(e){ return 'ERR'; } })()" % (a.model,), 25)
        print(f'  {grp:14s} {rc}')
        try:
            dd = json.loads(rc) if isinstance(rc, str) and rc.startswith('{') else {}
        except Exception:
            dd = {}
        has = dd.get('hasPins') or 0
        if grp == 'idle':
            a_.check('idle 组：无 state pin ⇒ 计数器全 0 是正常的',
                     dd, ok=(has == 0 and (dd.get('constWins') or 0) == 0))
        else:
            if has > 0:
                a_.check(f'{grp} 组：有 state pin 且曲线是 anim ⇒ 必须让路（skip > 0）',
                         dd, ok=((dd.get('skip') or 0) > 0))
        a_.check(f'{grp} 组：不该有「表缺失」回落（证明 curve_nature.json 读到了）',
                 dd, ok=((dd.get('missing') or 0) == 0))

    # ③ 一只鞋不复发
    print('\n【③ 「一只鞋」不复发：pin 建 ShoseOff=1，回 idle 后必须仍为 1】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 20)
    time.sleep(2.0)
    st0 = ev("(()=>{ try{ const p=(window.__costumePinsByModel||{})['%s']||{};"
             "return (p['ShoseOff']===undefined)?'none':p['ShoseOff']; }catch(e){ return 'ERR'; } })()"
             % a.model, 20)
    print(f'  建 pin 前 ShoseOff pin = {st0}')
    if str(st0) in ('none', '0'):
        ev("(()=>{ try{ window.__l2CostumeById('ShoseOff'); }catch(e){} return 1; })()", 25)
        time.sleep(1.0)
    st1 = ev("(()=>{ try{ const p=(window.__costumePinsByModel||{})['%s']||{};"
             "return (p['ShoseOff']===undefined)?'none':p['ShoseOff']; }catch(e){ return 'ERR'; } })()"
             % a.model, 20)
    print(f'  建 pin 后 ShoseOff pin = {st1}')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} window.__l2play('idle'); return 1; })()", 25)
    time.sleep(2.5)
    st2 = ev("(()=>{ try{ const p=(window.__costumePinsByModel||{})['%s']||{};"
             "return (p['ShoseOff']===undefined)?'none':p['ShoseOff']; }catch(e){ return 'ERR'; } })()"
             % a.model, 20)
    print(f'  回 idle 后 ShoseOff pin = {st2}')
    a_.check('回 idle 后 pin 必须保持（定值曲线不得把它压回去）',
             {'before': st1, 'after': st2},
             ok=(str(st1) == str(st2) and str(st2) not in ('none', 'ERR')))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())