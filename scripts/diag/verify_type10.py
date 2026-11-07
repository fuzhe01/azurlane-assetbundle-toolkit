#!/usr/bin/env python3
"""验收 type=10 每帧钩子（4 条可证伪判据）。

## 判据（子代理给定，全部可证伪）
```
① mojiaduoer_3 的 parameter_range 分诊：钉 touch_idle12 <120 ⇒ 只播 touch_idle10/11；
   ≥120 ⇒ 只播 touch_idle8/9。**两行不能同时播**
② ankeleliqi_4/TouchDrag5（trigger_name='touch_drag5'）**不能被拼成 touch_drag513**
③ 防重入：同一组驻留期内只触发 1 次；切组再回来能再触发
④ rate 越大触发越晚：0.22 vs 0.96 触发时刻必须不同
```
## 本次只做「钩子在运行 + 出口可用」的基础验证
（②③④ 需要逐模型长时观察，先确认机制活着）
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
PREF = os.path.join(ROOT, '.diag', 't10')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def run(model, port, poses, watch_sec=8.0):
    import chrome_tree
    import websocket
    import paths as P

    pe = PREF.replace('\\', '\\\\')
    kill = ("$ErrorActionPreference='SilentlyContinue';"
            "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('  ✗ 连不上')
        return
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

    print(f'\n  ==== {model} ====')
    api = ev("(()=>typeof window.__l2Type10Dbg==='function')()", 20)
    print(f'    __l2Type10Dbg 可用: {api}')
    if api is not True:
        ws.close()
        return

    for pose in poses:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        print(f'\n    进入 {pose}：')
        # 逐秒采样，看 elapsed 增长 + 是否触发
        t_prev = None
        for k in range(int(watch_sec)):
            time.sleep(1.0)
            d = ev("(()=>JSON.stringify(window.__l2Type10Dbg()))()", 25)
            try:
                j = json.loads(d) if isinstance(d, str) else {}
            except Exception:
                j = {}
            rows = j.get('rows') or []
            prs = [r for r in rows if r.get('pr')]
            print(f'      t={k+1}s group={j.get("group")} idle={j.get("idle")} '
                  f'nt={j.get("nt")} applied={j.get("applied")} '
                  f'rows={len(rows)} 带pr={len(prs)}')
            if k == 0 and prs:
                for r in prs[:2]:
                    print(f'        pr行: action={r.get("action")} pr={r.get("pr")}')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_type10'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=10190)
    a = ap.parse_args()

    print('=' * 92)
    print('验收 type=10 每帧钩子（机制是否活着 + 出口是否可用）')
    print('=' * 92)

    # mojiaduoer_3：4 条带 parameter_range 的模型
    run('mojiaduoer_3', a.port, ['idle7', 'idle8'], 7.0)
    # dafeng_7：单行 rate=0.9，对照组
    run('dafeng_7', a.port + 1, ['idle7'], 7.0)

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · `nt` 应随时间单调增（0 → 1）—— 证明 `_timingOf` 取到了真实进度
  · 带 pr 的行数：mojiaduoer_3 应为 **4**（导出器补齐的证据）
  · `applied` 在 nt >= rate 后出现，且**只有一个 key**（不分诊时会是两条，现在应只有一条）
  · 若 `nt` 恒 0 ⇒ 时间字段又取错了（第一版就是恒 0 ⇒ 永不触发）''')
    return 0


if __name__ == '__main__':
    sys.exit(main())
