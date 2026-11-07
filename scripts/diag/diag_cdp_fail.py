#!/usr/bin/env python3
"""S528 诊断 CDP 失败：`diag_pstate_conflict.py` 全部返回 'CDP'

## 为什么（我的探针写法与 chrome_tree.launch 的 quota 交互）
```
CT.launch(...) 现在内部会 enforce_quota：
  ① 起 PowerShell 数进程（~1s）
  ② 若超限则清 + sleep 1.2s + 等归零（最多 CHROME_WAIT_S）
⇒ 反复 launch 时，每一步都多花 1~2s
⇒ 而我的探针在 launch 后**立刻**轮询 /json（只等 90×0.5s = 45s）
⇒ 若 quota 占据了大部分时间，Chrome 可能还没起监听端口
⇒ 返回 'CDP'

## 但也可能是更简单的错：端口号冲突
```
我用 `11300 + i*2` = 11300/11302/11306/11308
⇒ 上一次运行残留若还占着这些端口 ⇒ 新实例绑不上
```

## 本脚本：逐项确认（不跑 Chrome）
```
① 端口占用情况
② chrome_tree 的 quota 当前参数
③ launch 后 Chrome 进程是否真的起来（单独测一个）
```
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'


def main():
    import chrome_tree as CT
    import paths as P

    print('=' * 84)
    print('S528 CDP 失败诊断')
    print('=' * 84)
    print('\n[① quota 参数]')
    print('  HARD_MAX=%d  SYSTEM_MAX=%s  WAIT_S=%.0f  GAP_S=%.1f  STRICT=%s'
          % (CT.CHROME_HARD_MAX, getattr(CT, 'CHROME_SYSTEM_MAX', '?'),
             CT.CHROME_WAIT_S, CT.CHROME_MIN_GAP_S,
             getattr(CT, 'CHROME_STRICT', '?')))
    print('  当前 diag 进程: %s' % CT._diag_chrome_count())
    print('  当前 system 进程: %s' % getattr(CT, '_system_chrome_count', lambda: '?')())

    print('\n[② 端口占用]')
    for port in (11300, 11302, 11306, 11308):
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                            "(Get-NetTCPConnection -LocalPort %d -ErrorAction SilentlyContinue "
                            "| Measure-Object).Count" % port],
                           capture_output=True, text=True, creationflags=0x08000000)
        print('  port %d: %s 个连接' % (port, (r.stdout or '0').strip()))

    print('\n[③ 单测一个 launch + CDP]')
    pref = os.path.join(ROOT, '.diag', 's528_%d' % os.getpid())
    os.makedirs(pref, exist_ok=True)
    t0 = time.time()
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=11400', '--remote-allow-origins=*',
                      '--user-data-dir=%s' % pref, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000', '--disable-background-timer-throttling',
                      URL + '?ship=mingji_2'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('  launch 耗时 %.2fs, pid=%d' % (time.time() - t0, proc.pid))
    time.sleep(3)
    print('  3s 后 diag 进程数: %s' % CT._diag_chrome_count())
    import urllib.request
    for attempt in range(20):
        try:
            tabs = json.load(urllib.request.urlopen('http://127.0.0.1:11400/json'))
            pages = [t for t in tabs if 'gallery_v2' in t.get('url', '')]
            print('  ✅ CDP 可用（第%d次尝试）tabs=%d，gallery页=%d'
                  % (attempt + 1, len(tabs), len(pages)))
            if pages:
                print('     ws=%s' % (pages[0].get('webSocketDebuggerUrl') or 'none')[:70])
            break
        except Exception as e:
            time.sleep(0.5)
    else:
        print('  ❌ 10s 内 CDP 不可用')

    CT.kill_tree(proc.pid, profile=pref)
    time.sleep(2)
    CT._purge_all_diag()
    time.sleep(1)
    print('\n  结束残留: %s' % CT._diag_chrome_count())
    return 0


if __name__ == '__main__':
    import json
    sys.exit(main())