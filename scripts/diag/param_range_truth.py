#!/usr/bin/env python3
"""核对 moc3 运行时的真实值域 vs 源表 range，判断「写死值超范围」是否真异常。

## 疑点
`gaoxiong_7` / `Touch_drag21`：
  · 源表 `range` = `[0, 4]`
  · 动作曲线写死值 = **6**
  · ⇒ 6 超出了源表声明的范围

两种解释：
| # | 解释 |
|---|---|
| A | moc3 真实值域更大（如 [0,30]），`range` 只是「玩家拖动范围」的另一概念 |
| B | 数据本身有问题（曲线写了超范围值，运行时会被 core 钳制）|

## 判据
读 moc3 的 `getParameterMinimumValue/MaximumValue`（运行时真值域），
与源表 `range` 对比。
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
PREF = os.path.join(ROOT, '.diag', 'prange')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('param_range_truth'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='gaoxiong_7')
    ap.add_argument('--params', default='Touch_drag19,Touch_drag20,Touch_drag21')
    ap.add_argument('--port', type=int, default=9964)
    a = ap.parse_args()
    ps = [x.strip() for x in a.params.split(',') if x.strip()]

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
                        '--window-size=1400,950',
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
                    return '__EXC:' + str(det.get('description') or '')[:130]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 88)
    print(f'{a.model} —— moc3 运行时值域 vs 源表 range')
    print('=' * 88)

    v = ev(f"""(()=>{{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const out={{}};
      for(const pn of {json.dumps(ps)}){{
        const i=c.getParameterIndex(pn);
        if(i<0){{ out[pn]={{missing:true}}; continue; }}
        out[pn]={{
          i, lo:+c.getParameterMinimumValue(i), hi:+c.getParameterMaximumValue(i),
          def:+c.getParameterDefaultValue? +c.getParameterDefaultValue(i) : null,
          cur:+c.getParameterValueByIndex(i),
        }};
      }}
      return JSON.stringify(out);
    }})()""", 30)
    print(f'\n  {v}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print("  · moc3 的 lo/hi 是运行时真值域（core 会钳制到它）")
    print("  · 源表 range 是玩家拖动范围（前端选用）")
    print("  · 若写死值 <= moc3.hi ⇒ 不是数据错误，只是超出玩家拖动范围 ⇒ 属正常设计")
    print("  · 若写死值 >  moc3.hi ⇒ core 会钳制，曲线写了无效值")

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
