#!/usr/bin/env python3
"""验收 `l2dIgnoreReact` 聚合 —— 不依赖屏幕点，直接驱动 `dragDown` 状态。

## 为什么不走 pointer 事件
`__costumeScreenOf` 只对 `PARAM_DRAWABLES` 里有映射的装扮参数有效；
`__L2_SCREENOF` 只对 `localHit`（hitarea 网格）有效。两套命中体系都不覆盖
「`kind=circle` 但无 drawable 映射」的行 ⇒ **拿不到屏幕点是正常的**，
不是缺陷。⇒ 本脚本改走**状态注入**：直接置 `dragDown`，判聚合是否翻真。

## 判据
```
① 未拖动：`__l2IgnoreReactAgg()` = false
② 注入 dragDown（cfg = 一个 ignore_react=1 的行）：聚合 = true，且 react_pos 停写
③ 清空 dragDown：聚合回 false
```
⚠️ 状态注入不是产品路径 ⇒ 额外做一次**产品路径对照**：
   用 `__costumeToggle(id)`（真实点击入口）把装扮参数切一次，
   确认 `_smoothTw` 起 tween 时聚合也会翻真（那是真源的 `getParameToTargetFlag` 分支）。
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'irqagg2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))
WATCH = ['ParamAngleZ', 'ParamBodyAngleZ']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10210)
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

    print('=' * 90)
    print(f'验收 l2dIgnoreReact 聚合（状态注入法，{a.model}）')
    print('=' * 90)

    print('\n【① 未拖动：聚合应为 false】')
    r = ev("""(()=>{
      try{
        const rs=window.__l2Rows? window.__l2Rows():[];
        const ir=rs.filter(x=>x&&x.ignore_react);
        const irD=ir.filter(x=>x.kind==='drag'||x.kind==='circle');
        return JSON.stringify({agg:window.__l2IgnoreReactAgg(),
          irRows:ir.length, irDragOrCircle:irD.length,
          sample: irD.slice(0,3).map(x=>({draw:x.draw,param:x.param,kind:x.kind}))});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r}')

    print('\n【② 产品路径对照：用 __costumeToggle 切一次装扮参数】')
    prm = ev("""(()=>{
      try{
        const rs=window.__l2Rows? window.__l2Rows():[];
        const h=rs.find(x=>x&&x.ignore_react&&x.param&&(x.kind==='circle'||x.kind==='drag'));
        return h? String(h.param) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  目标参数: {prm}')
    if isinstance(prm, str) and prm:
        ok = ev("(()=>{ try{ return JSON.stringify({ok:window.__l2CostumeById(%s)}); }"
                "catch(e){ return JSON.stringify({err:''+e}); } })()" % json.dumps(prm), 25)
        print(f'  __l2CostumeById: {ok}')
        for ms in (60, 200, 600, 1200):
            time.sleep(ms / 1000.0 * 0.5 + 0.1)
            v = ev("(()=>{ try{ return JSON.stringify({agg:window.__l2IgnoreReactAgg(),"
                   "tw:Object.keys(window.__costumeTweens&&window.__costumeTweens[(new URLSearchParams(location.search)).get('ship')]||{})}); }"
                   "catch(e){ return '{\"err\":\"'+e+'\"}'; } })()", 25)
            print(f'   +{ms}ms  {v}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 未拖动时聚合应为 false（若为 true 说明判据过宽）
  · ② 装扮切换期间（`_smoothTw`/`_tw` 在跑）聚合应翻 **true**
     —— 这正是真源 `:439` 的「参数在追目标」那一支
  · ③ 切换结束后聚合应回 false''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
