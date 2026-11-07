#!/usr/bin/env python3
"""§325b 直接实测：`groups` 里到底有没有 main_*、`mm` 闭包为何不可达。

## 二分两个问题
```
问题 A：`pool: []` —— mainIdleGroups() 返回空
        ⇒ 是 `groups` 空？还是 main_* 不存在？还是 cap 过滤掉了？
问题 B：`ReferenceError: mm is not defined`
        ⇒ 同作用域（L2057 与 L2226 都是 4 空格）却不可达
        ⇒ 需要用「不依赖闭包」的方式读同一个对象来对照
```

## 本脚本
```
① 用 `window.__l2ModelRef()` 现取 motionManager.definitions 的 keys
   ⇒ 数出 main_* 有几个（这是「不依赖闭包」的对照）
② 读 `window.__l2MainPool`（若已存在）看闭包版返回什么
③ 读 `window.__l2IdleAutoDiag()` 的 pool/cur
④ 直接 eval `typeof mm` 在全局（应为 undefined，用来证明探针上下文无 mm）
   ⇒ 若诊断出口也报 mm 未定义，说明**闭包引用确实断了**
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_groups_vs_mm'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10630)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    PREF = os.path.join(ROOT, '.diag', 'gdiag')
    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        '--disable-background-timer-throttling',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=120):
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

    print('=' * 92)
    print('§325b 二分：groups 内容 vs mm 闭包可达性')
    print('=' * 92)

    print('\n【① 不依赖闭包：直接读 motionManager.definitions】')
    r = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const mm2=m.internalModel.motionManager;
        const defs=mm2.definitions||{};
        const keys=Object.keys(defs);
        const mains=keys.filter(k=>/^main_\\d+$/.test(k)).sort();
        return JSON.stringify({nKeys:keys.length, nMain:mains.length,
                               mains:mains.slice(0,10), sample:keys.slice(0,8)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r}')

    print('\n【② 闭包版：window.__l2MainPool（若存在）】')
    r2 = ev("(()=>{ try{ return JSON.stringify(window.__l2MainPool?window.__l2MainPool():'(无出口)'); }"
            "catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'  {r2}')

    print('\n【③ 诊断出口 __l2IdleAutoDiag】')
    r3 = ev("(()=>{ try{ return JSON.stringify(window.__l2IdleAutoDiag?window.__l2IdleAutoDiag():'(无)'); }"
            "catch(e){ return 'ERR:'+e; } })()", 25)
    print(f'  {r3}')

    print('\n【④ 全局作用域里 mm 是否存在】')
    r4 = ev("(()=>{ try{ return typeof mm; }catch(e){ return 'THROW:'+e; } })()", 20)
    print(f'  typeof mm = {r4}   （探针在全局上下文，预期 undefined）')

    print('\n【⑤ 用 __l2ModelRef 现取 currentGroup】')
    r5 = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const st=(m.internalModel.motionManager.state)||{};
        return JSON.stringify({cur:String(st.currentGroup||''), groupsKeys:Object.keys(m.internalModel.motionManager.groups||{}).slice(0,8)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {r5}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 若 ① 里 nMain > 0 而 ③ 的 pool 为空
    ⇒ **闭包版 mainIdleGroups 没拿到 groups**（不是数据缺失）
    ⇒ 修法：mainIdleGroups 改用 window.__l2ModelRef() 现取
  · 若 ① 里 nMain = 0
    ⇒ 数据层真的没有 main_* 组 ⇒ 30s 自动播在本模型不适用（换模型验证）
  · 若 ④ 是 THROW 而 ③ 报 mm 未定义
    ⇒ 证明诊断出口的闭包引用确实断了 ⇒ 同样改用现取''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())