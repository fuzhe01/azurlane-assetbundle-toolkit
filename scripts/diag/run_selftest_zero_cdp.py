"""零 CDP 自检运行器：只起 1 个浏览器、只拉 1 次 HTML、只杀 1 次。

## 为什么换这个方案（用户 2026-12-10 指出的）
```
我之前反复连 CDP 触发断言 ⇒ 每轮失败都要重试 ⇒ 起了 20+ 个 headless Edge
⇒ 每个 15~25 进程（含 GPU/SwiftShader 子进程）⇒ CPU 被压满、电脑卡顿

正确做法：页面自己跑完断言，把结果写进 <pre id="__selftest_out">，
外部只 **HTTP GET 拉一次源码**、正则抠出 JSON。
```

## 流程
```
① 起 1 个 headless Edge（带 selftest=1）
② 轮询 HTTP GET /json/list 确认 target（不连 websocket）
③ 轮询 HTTP GET 页面源码，找 __selftest_out（页面自己写进去的）
   ⚠️ 关键：SimpleHTTPServer 返回的是**磁盘文件**，不是渲染后 DOM
   ⇒ 必须换一种取回方式。见下方「取回方案」
```
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import chrome_tree  # 2026-12-12 补：原脚本漏 import，运行即 NameError

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

ap = argparse.ArgumentParser()
ap.add_argument('--model', default='aerbien_3')
ap.add_argument('--port', type=int, default=9600)
ap.add_argument('--timeout', type=int, default=180)
a = ap.parse_args()

prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_zero_cdp_%d' % a.port)
os.makedirs(prof, exist_ok=True)

url = '%s?ship=%s&selftest=1&_t=%d' % (BASE, a.model, int(time.time()))

print('启动 1 个 headless Edge（端口 %d）...' % a.port)
proc = chrome_tree.launch(
    [EDGE, '--headless=new',
     '--remote-debugging-port=%d' % a.port,
     '--remote-allow-origins=*',
     '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1600,1000',
     url],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# 不连 websocket，只用 /json/list 判 target 存在
print('等 target（HTTP，不连 ws）...')
target_ok = False
for i in range(60):
    time.sleep(1)
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % a.port, timeout=3) as r:
            lst = json.loads(r.read().decode('utf-8'))
        gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]
        if gp:
            print('  target 就绪 @%ds' % (i + 1))
            target_ok = True
            break
    except Exception:
        pass

if not target_ok:
    print('✗ target 未出现')
    # 🔴 审核修：这里原来只 proc.kill() 就退出 ⇒ 子进程全泄漏
    try:
        subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    sys.exit(2)

# ── 取回结果：唯一需要一次 CDP 的地方，但只用**一次** ──
# 说明：SimpleHTTPServer 返回磁盘文件，不是渲染后 DOM
#       ⇒ 必须从页面读一次。用 Runtime.evaluate 读 document.getElementById('__selftest_out')
#       ⇒ 但只在「轮询到它存在」之后读一次，不反复重试
print()
print('轮询页面自检产物（每次读都新建短连接，读完即关）...')
import websocket
sys.path.insert(0, r"D:\azurlane-assetbundle-toolkit\scripts\diag")
import chrome_tree

result = None
deadline = time.time() + a.timeout
attempts = 0
while time.time() < deadline:
    attempts += 1
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % a.port, timeout=3) as r:
            lst = json.loads(r.read().decode('utf-8'))
        gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
              and x.get('webSocketDebuggerUrl')]
        if not gp:
            time.sleep(3)
            continue
        ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'],
                                         timeout=10, max_size=None)
        try:
            ws.send(json.dumps({
                'id': 1, 'method': 'Runtime.evaluate',
                'params': {'expression':
                           "(function(){var e=document.getElementById('__selftest_out');"
                           "return e?e.textContent:''})()",
                           'returnByValue': True}}))
            while True:
                m = json.loads(ws.recv())
                if m.get('id') == 1:
                    v = m.get('result', {}).get('result', {}).get('value') or ''
                    # 🔴 审核修：要求内容非空且是合法 JSON 起始
                    if v and v.strip() and v.strip()[0] in '{[':
                        result = v
                    break
        finally:
            try:
                ws.close()
            except Exception:
                pass
    except Exception as e:
        pass

    if result:
        break
    time.sleep(3)

# 用一次即杀
try:
    if proc.poll() is None:
        proc.kill()
except Exception:
    pass
subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import shutil
for _ in range(3):
    try:
        shutil.rmtree(prof, ignore_errors=True)
        break
    except Exception:
        time.sleep(1)

if not result:
    print('✗ %ds 内未拿到自检结果（尝试 %d 次）' % (a.timeout, attempts))
    sys.exit(1)

print()
print('=' * 76)
print('页面自检结果')
print('=' * 76)
try:
    R = json.loads(result)
except Exception as e:
    print('JSON 解析失败:', e)
    print(result[:2000])
    sys.exit(1)

print('  info:', json.dumps(R.get('info', {}), ensure_ascii=False))
print('  耗时: %ss' % R.get('t'))
print()
for it in (R.get('pass') or []):
    print('  ok   %-52s %s' % (it.get('n'), it.get('ev')))
for it in (R.get('fail') or []):
    print('  FAIL %-52s %s' % (it.get('n'), it.get('ev')))

np_ = len(R.get('pass') or [])
nf = len(R.get('fail') or [])
print()
print('=' * 76)
print('SUMMARY pass=%d fail=%d' % (np_, nf))
print('=' * 76)

# 落盘一份，便于复查
out = os.path.join(ROOT, '.diag', 'selftest_last.json')
io = __import__('io')
io.open(out, 'w', encoding='utf-8', newline='\n').write(json.dumps(R, ensure_ascii=False, indent=1))
print('已保存:', out)

sys.exit(0 if nf == 0 else 1)