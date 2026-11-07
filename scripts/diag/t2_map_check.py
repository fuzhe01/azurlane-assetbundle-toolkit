#!/usr/bin/env python3
"""T2 根因定案（最后一环）：`PARAM_DRAWABLES[model]` 里有没有装扮参数的映射。

## 已确认
```
COSTUME['ougen_8']          = 13 个条目（含 ShoseOff）   ✅
PARAM_DRAWABLES['ougen_8']  = 350 个键                   ✅
drawableCount               = 842                        ✅
costumeBoxes()              = []                         ❌
```
⇒ 三个前置条件都满足，所以 `buildCosGeo` 返回空的唯一可能：
   **循环体里 `map[it.id]` 为空 ⇒ 第 3936 行 `continue` 跳过全部 13 个条目。**

sampleKeys 是 `All_X/All_Y/All_Angle/All_Size/guangxiaobianhua/Physics_AngleX/...`
—— **里面没有 `ShoseOff` / `Stock1` / `Stock2` 任何装扮参数名**。

## 本脚本验证
逐个检查 13 个装扮 id 在 `PARAM_DRAWABLES` 里的映射；并给出「若为空，热区就永远建不出来」的结论。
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 't2map')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_map_check'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=9996)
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
                        '--window-size=1200,800',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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

    def ev(expr, t=40):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'T2 根因定案（{a.model}）：13 个装扮参数在 PARAM_DRAWABLES 里的映射')
    print('=' * 92)

    v = ev(f"""(()=>{{
      const C=(window.COSTUME||{{}})['{a.model}']||[];
      const PD=(window.PARAM_DRAWABLES||{{}})['{a.model}']||{{}};
      const out=[];
      for(const it of C){{
        const k=it.id;
        const m=PD[k];
        out.push({{id:k, hasMap:Array.isArray(m), n:Array.isArray(m)?m.length:0}});
      }}
      return JSON.stringify(out);
    }})()""", 25)
    print(f'\n【逐个核对】')
    try:
        arr = json.loads(v) if isinstance(v, str) else []
    except Exception:
        arr = []
    ok = 0
    for r in arr:
        mark = '✅' if r.get('hasMap') and r.get('n') else '❌'
        if r.get('hasMap') and r.get('n'):
            ok += 1
        print(f"  {mark} {r.get('id'):<18} hasMap={r.get('hasMap')} n={r.get('n')}")

    print(f'\n  ⇒ 有映射的: {ok} / {len(arr)}')

    print('\n' + '=' * 92)
    print('【定案】')
    print('=' * 92)
    if ok == 0:
        print('''  ⇒ **13 个装扮参数在 PARAM_DRAWABLES 里**全都没有映射**。
     ⇒ `buildCosGeo()` 的 `for(const it of rows)` 每次都在 `if(!idxs||!idxs.length) continue;`
        被跳过 ⇒ `out` 恒为空 ⇒ `costumeBoxes()` 恒为 `[]`。
     ⇒ `costumeHitAt()` 永远返回 null ⇒ 画面点击**永远不会**调 `costumeToggle`
     ⇒ **T2「双脚鞋联动没有实现」的真根因 = 装扮参数热区从未被构建出来**（与联动无关！）

  **联动代码本身是对的**（`__l2CostumeById` 面板路径实测 ShoseOff→1 时 Param352→1）。
  缺的是「画面点击能不能找到那个热区」。
''')
    else:
        print(f'  ⇒ 有 {ok} 个有映射 ⇒ 需要再看具体是哪些没有，以及它们是否就是用户点不动的那些。')

    print('\n【为什么 PARAM_DRAWABLES 里没有装扮参数】')
    v2 = ev("""(()=>{
      const PD=(window.PARAM_DRAWABLES||{})['ougen_8']||{};
      const ks=Object.keys(PD);
      return JSON.stringify({total:ks.length,
        hasShose:ks.filter(k=>/shose/i.test(k)),
        hasStock:ks.filter(k=>/stock/i.test(k)),
        sample:ks.slice(0,12)});
    })()""", 25)
    print(f'  {v2}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
