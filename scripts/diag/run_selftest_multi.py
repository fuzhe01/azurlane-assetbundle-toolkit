"""多模型验证 view.set 修复：用零 CDP 方案，逐个模型跑页内自检。

## 为什么需要
```
aerbien_3 上 p10 f0（全过）
但单个模型可能是偶然 —— 必须证明普适
```

## 方案（零 CDP）
```
只用 HTTP /json/list 找到 target，读一次 <pre> 内容（自检已写进去）
不连 websocket 反复求值 ⇒ 不会堆进程
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

ap = argparse.ArgumentParser()
ap.add_argument('--models', default='aerbien_3,wuzang_3,feiteliekaer_4,adaerbote_3')
ap.add_argument('--port', type=int, default=18900)
ap.add_argument('--timeout', type=int, default=200)
a = ap.parse_args()

models = [m.strip() for m in a.models.split(',') if m.strip()]
results = []


def one(model, port):
    prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_multi_%d' % port)
    os.makedirs(prof, exist_ok=True)
    url = '%s?ship=%s&selftest=1&_t=%d' % (BASE, model, int(time.time()))

    proc = subprocess.Popen(
        [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
         '--remote-allow-origins=*', '--user-data-dir=' + prof,
         '--no-first-run', '--no-default-browser-check',
         '--noerrdialogs', '--do-not-de-elevate',
         '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
         '--window-size=1600,1000', url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 等 target
    ok = False
    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                ok = True
                break
        except Exception:
            pass

    out = None
    if ok:
        deadline = time.time() + a.timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                    lst = json.loads(r.read().decode('utf-8'))
                gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
                      and x.get('webSocketDebuggerUrl')]
                if gp:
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
                                if v:
                                    out = v
                                break
                    finally:
                        try:
                            ws.close()
                        except Exception:
                            pass
            except Exception:
                pass
            if out:
                break
            time.sleep(3)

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
    return out


print('多模型验证 view.set 修复（零 CDP）')
print('模型:', ', '.join(models))
print('=' * 76)

for i, m in enumerate(models, 1):
    port = a.port + i
    print()
    print('[%d/%d] %s ...' % (i, len(models), m))
    raw = one(m, port)
    if not raw:
        print('  ✗ 超时未拿到结果')
        results.append((m, None, None, 'timeout'))
        continue
    try:
        R = json.loads(raw)
    except Exception:
        print('  ✗ JSON 解析失败')
        results.append((m, None, None, 'parse'))
        continue
    np_ = len(R.get('pass') or [])
    nf = len(R.get('fail') or [])
    info = R.get('info') or {}
    fails = [x.get('n') for x in (R.get('fail') or [])]
    print('  pass=%d fail=%d  wait=%ss  cutTab=%r  k=%r'
          % (np_, nf, info.get('waitSec'),
             info.get('cutTab'),
             (info.get('applyDbg') or {}).get('k')))
    if fails:
        print('  fail 明细:', fails)
    results.append((m, np_, nf, fails))

print()
print('=' * 76)
print('汇总')
print('=' * 76)
print('  %-20s %6s %6s  %s' % ('模型', 'pass', 'fail', '备注'))
allok = True
for m, p, f, note in results:
    if p is None:
        print('  %-20s %6s %6s  %s' % (m, '-', '-', note))
        allok = False
    else:
        print('  %-20s %6d %6d  %s' % (m, p, f, '' if f == 0 else str(note)))
        if f != 0:
            allok = False

print()
print('结论:', '✅ 全部模型通过（修复普适）' if allok else '⚠️ 有模型未通过')
sys.exit(0 if allok else 1)