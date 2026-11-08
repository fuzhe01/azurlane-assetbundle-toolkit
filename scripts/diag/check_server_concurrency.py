#!/usr/bin/env python3
"""S745 实测当前服务器的**并发能力**（决定"改 ThreadingHTTPServer"是否有效）。

## 为什么必须实测（不能假设）
```
审核说：`_gallery_server.py` 是单线程 ⇒ 改 ThreadingHTTPServer（一行）
⇒ 但当前 8778 跑的是：`python -m http.server 8778 --directory Output`
⇒ 而 **Python 3.7+ 的 `-m http.server` 默认就用 ThreadingHTTPServer**
⇒ 若已是多线程 ⇒ "改一行"无效 ⇒ 中断根因在别处 ⇒ **改了也白改**
```

## 判据
```
并发发 2 个请求（一大一小），测总耗时：
  接近 max(t1,t2) ⇒ 并发 ⇒ 已是多线程
  接近 t1+t2      ⇒ 串行 ⇒ 单线程 ⇒ 才需要改
另外看服务器进程的线程数。
```
"""
import json
import os
import sys
import threading
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/'
BIG = BASE + 'motion_curve_sets.json'      # 36MB+
SMALL = BASE + 'index.html'


def fetch(url, out, key):
    t0 = time.time()
    try:
        r = urllib.request.urlopen(url, timeout=180)
        data = r.read()
        out[key] = {'bytes': len(data), 'sec': round(time.time() - t0, 2),
                    'ok': True}
    except Exception as e:
        out[key] = {'err': str(e)[:80], 'sec': round(time.time() - t0, 2),
                    'ok': False}
    out[key + '_end'] = time.time()


def main():
    print('=' * 92)
    print('S745 服务器并发能力实测')
    print('=' * 92)
    out = {}
    t0 = time.time()

    th1 = threading.Thread(target=fetch, args=(BIG, out, 'big'))
    th2 = threading.Thread(target=fetch, args=(SMALL, out, 'small'))
    th1.start()
    time.sleep(0.05)          # 让 big 先占住
    th2.start()
    th1.join()
    th2.join()
    total = time.time() - t0

    b, s = out.get('big', {}), out.get('small', {})
    print('')
    print('  大文件(%s): %s' % (BIG.split('/')[-1], json.dumps(b)))
    print('  小文件(index.html): %s' % json.dumps(s))
    print('  两者并发总耗时: %.2fs' % total)
    tb, ts = b.get('sec'), s.get('sec')
    if tb is None or ts is None:
        print('  ⚠️ 数据不足（某个请求失败）')
        return 1
    print('')
    print('  max(t_big, t_small) = %.2fs' % max(tb, ts))
    print('  t_big + t_small     = %.2fs' % (tb + ts))
    if total <= max(tb, ts) * 1.3:
        print('  ⇒ **并发（已是多线程）** ⇒ 改 ThreadingHTTPServer **无效**')
        verdict = 'threaded'
    elif total >= (tb + ts) * 0.8:
        print('  ⇒ **串行（单线程）** ⇒ 改 ThreadingHTTPServer **有效**')
        verdict = 'single'
    else:
        print('  ⇒ 介于两者之间（部分并发/受 GIL 影响）⇒ 需进一步查')
        verdict = 'partial'

    # 服务器线程数
    try:
        import subprocess
        r = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             "$p=(Get-NetTCPConnection -LocalPort 8778 -State Listen -EA 0).OwningProcess;"
             "if($p){ (Get-Process -Id $p).Threads.Count } else { 'NA' }"],
            capture_output=True, text=True, timeout=30, creationflags=0x08000000)
        print('')
        print('  服务器进程线程数: %s' % (r.stdout or '').strip())
        print('  （多线程进程 ≠ 多线程 HTTP 处理；辅助线程不参与请求）')
    except Exception as e:
        print('  线程数查询失败: %s' % str(e)[:60])

    print('')
    print('=' * 92)
    print('⇒ 判定: %s' % verdict)
    if verdict == 'threaded':
        print('  当前已是多线程 ⇒ **中断根因不是"单线程"**')
        print('  ⇒ 需另找：可能是 Chrome 实例竞争 / 内存压力 / 某个探针自身慢')
    elif verdict == 'single':
        print('  ⇒ 改为 ThreadingHTTPServer（或自建 threading server）')
    print('=' * 92)
    return 0


if __name__ == '__main__':
    sys.exit(main())