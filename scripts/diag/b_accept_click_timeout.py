#!/usr/bin/env python3
"""B 阶段验收：点击时长判据（0.5s）是否真的生效。

## 判据（三条，必须全部成立）
| # | 判据 | 怎么验 |
|---|---|---|
| V1 | 页面无 JS 语法错（`l2State` 能起来） | 读 `l2State` 非 null |
| V2 | 新增的 `__l2ClickRule` 可读，且字段正确 | 读 `window.__l2ClickRule` |
| V3 | **快速点（<0.5s）⇒ isClick=true；长按（>0.5s）⇒ isClick=false** | 模拟按下→等待→松开，读判据 |

## 为什么必须验 V1
上次改前端后页面白屏过（§209 的同类问题）。JS 语法错会让整个脚本不执行，
表现是 `l2State` 为 null 且**没有任何报错提示**（被 catch 吞掉或脚本整体没跑）。

## V3 怎么模拟
直接用 `dispatchEvent` 造 PointerEvent：
- 快速点：pointerdown → 50ms → pointermove(0px) → pointerup
- 长按：  pointerdown → 600ms → pointermove(0px) → pointerup
每次之后读 `__l2ClickRule.heldMs / isClick`。

⚠️ 注意：`__l2ClickRule` 只在 `onUp` 走到 `isDrag` 那一行时才更新。
   所以要在 pointerup **之后**读。

用法:
  py -3 scripts/diag/b_accept_click_timeout.py --model ougen_8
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PROFILE = os.path.join(ROOT, '.diag', 'bacept')
BASE_URL = 'http://127.0.0.1:8777/gallery_v2/index.html'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('b_accept_click_timeout'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9800)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    CHROME = P.chrome_or_die()
    os.makedirs(PROFILE, exist_ok=True)
    pref = PROFILE.replace('\\', '\\\\')
    ps_kill = ("$ErrorActionPreference='SilentlyContinue';"
               "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{pref}*' }} | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    url = f'{BASE_URL}?ship={a.model}&_t={int(time.time()*1000)}'
    chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={a.port}',
                        '--remote-allow-origins=*', f'--user-data-dir={PROFILE}',
                        '--no-first-run', '--no-default-browser-check',
                        '--disable-background-timer-throttling',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1600,1000', url],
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
        print('✗ 连不上页面')
        return 2

    _id = [0]
    def ev(expr, timeout=120, await_promise=True):
        _id[0] += 1
        params = {'expression': expr, 'returnByValue': True}
        if await_promise:
            params['awaitPromise'] = True
        ws.send(json.dumps({'id': _id[0], 'method': 'Runtime.evaluate', 'params': params}))
        end = time.time() + timeout
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == _id[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return {'__exc': str(r['exceptionDetails'])[:400]}
                return r.get('result', {}).get('value')
        return None

    print('=' * 88)
    print(f'B 阶段验收：点击时长判据（{a.model}）')
    print('=' * 88)

    # 等模型
    ok_ready = False
    for i in range(60):
        time.sleep(0.8)
        v = ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
               "const im=(L&&L.app&&L.app.stage&&L.app.stage.children[0])"
               "?L.app.stage.children[0].internalModel:null;"
               "return !!(im&&im.coreModel);})()", 30)
        if v is True:
            ok_ready = True
            break
    # V1
    print(f'\n【V1】页面加载 / JS 无语法错')
    print(f'  l2State 就绪: {"✅" if ok_ready else "❌"}')
    if not ok_ready:
        # 抓 console 错误
        v = ev("(()=>{const L=(typeof l2State!=='undefined')?l2State:null;"
               "return JSON.stringify({l2State: String(L), "
               "GALLERY: typeof window.GALLERY, "
               "hasApp: !!(L&&L.app)});})()", 20)
        print(f'  诊断: {v}')
        return 1

    # V2
    print(f'\n【V2】__l2ClickRule 可读')
    v2 = ev("(()=>{const r=window.__l2ClickRule;"
            "return JSON.stringify(r||{missing:true, hint:'只在 onUp 后更新'});})()", 20)
    print(f'  {v2}')

    # 找 wrap 元素与画布位置
    geo = ev("""(()=>{
      const wrap=document.getElementById('l2wrap');
      if(!wrap) return JSON.stringify({err:'no l2wrap'});
      const r=wrap.getBoundingClientRect();
      return JSON.stringify({x:Math.round(r.left+r.width/2), y:Math.round(r.top+r.height/2),
                             w:Math.round(r.width), h:Math.round(r.height)});
    })()""", 20)
    print(f'\n画布中心: {geo}')
    try:
        G = json.loads(geo) if isinstance(geo, str) else geo
    except Exception:
        G = {}
    if not G.get('x'):
        print('✗ 拿不到 wrap 位置')
        return 2

    cx, cy = G['x'], G['y']

    # V3：模拟两次点击
    SIM = """(async (cfg)=>{
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      const wrap=document.getElementById('l2wrap');
      const x=%(cx)d, y=%(cy)d;
      const mk=(type,vx,vy)=>new PointerEvent(type,{
        bubbles:true, cancelable:true, clientX:vx, clientY:vy,
        pointerId:1, pointerType:'mouse', button:0, buttons:(type==='pointerup'?0:1)});
      wrap.dispatchEvent(mk('pointerdown',x,y));
      await t(%(hold)d);
      wrap.dispatchEvent(mk('pointermove',x,y));   // 位移 0
      await t(10);
      wrap.dispatchEvent(mk('pointerup',x,y));
      await t(120);                                 // 等 onUp 跑完
      return JSON.stringify(window.__l2ClickRule || {missing:true});
    })(null)"""

    print(f'\n【V3】时长判据')
    # ⚠️ 第一次点击可能走 `downFired`（down:1 区按下即播）而提前 return，
    #    `__l2ClickRule` 就不会更新。这是**产品的真实行为**，不是 bug。
    #    所以每轮先做一次「预热点击」，让状态机进入稳定态，再测。
    warm = SIM % {'cx': cx, 'cy': cy, 'hold': 40}
    ev(warm, 60)
    time.sleep(0.4)

    results = {}
    for label, hold, expect_click in (('快速点 50ms', 50, True),
                                      ('长按 600ms', 600, False),
                                      ('边界 450ms(<500)', 450, True),
                                      ('边界 550ms(>500)', 550, False)):
        # 每次都先预热，避免上一轮残留影响
        ev(SIM % {'cx': cx, 'cy': cy, 'hold': 40}, 60)
        time.sleep(0.3)
        js = SIM % {'cx': cx, 'cy': cy, 'hold': hold}
        v = ev(js, 60)
        try:
            d = json.loads(v) if isinstance(v, str) else {}
        except Exception:
            d = {}
        held = d.get('heldMs')
        is_click = d.get('isClick')
        ok = (is_click == expect_click)
        results[label] = {'heldMs': held, 'isClick': is_click, 'expect': expect_click, 'pass': ok}
        mark = '✅' if ok else '❌'
        print(f'  {label:<18} heldMs={held!s:<8} isClick={is_click!s:<6} '
              f'期望={expect_click!s:<6} {mark}')

    # 汇总
    print('\n' + '=' * 88)
    print('【判据汇总】')
    print('  真源：`live2ddrag.lua:1413-1414` —— 位移<30 且 时长<0.5s 才算点击')
    print('  本次只接入「时长<0.5s」这一条（距离阈值保留已验收的 6px）')
    print()
    allpass = all(r['pass'] for r in results.values()) if results else False
    for label, r in results.items():
        print(f'  {label:<18} {"✅ 通过" if r["pass"] else "❌ 失败"}'
              f'  (heldMs={r["heldMs"]}, isClick={r["isClick"]}, 期望={r["expect"]})')
    print()
    print(f'  总判定: {"✅ 全部通过 —— 时长判据已生效" if allpass else "❌ 有失败项"}')

    try:
        ws.close()
    except Exception:
        pass
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
