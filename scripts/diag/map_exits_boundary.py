"""决定性只读扫描：按定义行号排序逐个读出口 typeof，找存在/不存在的分界点。

## 为什么这样做（停止猜测）
我连续猜错3次（type14/闭包注入/没进视图）。
不再猜单一原因，改为画"出口存在性地图"：
  1. 从源码提取所有 window.__l2Xxx = 定义及其行号
  2. 在真页面逐个读 typeof
  3. 找最后一个"存在"与第一个"undefined"的行号边界
     ⇒ 边界就是 renderLive2D 提前 return 的位置

## 只读，不改任何产品代码
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'
port = 24000
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_map_%d' % port)
os.makedirs(prof, exist_ok=True)

# ① 从源码提取出口定义（行号 + 名字），排除注释
lines = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
                encoding='utf-8', errors='replace').read().split('\n')
exits = []
seen = set()
for i, l in enumerate(lines, 1):
    t = l.strip()
    if t.startswith(('*', '//', '/*')):
        continue
    m = re.search(r'window\.(__l2\w+)\s*=', l)
    if m:
        name = m.group(1)
        if name not in seen:
            seen.add(name)
            exits.append((i, name))

exits.sort()
print('源码出口总数: %d' % len(exits))

url = '%s?ship=aerbien_3&_t=%d' % (BASE, int(time.time()))
proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1600,1000', url],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

try:
    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                break
        except Exception:
            pass
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
    mid = [10]

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC'
                return r.get('result', {}).get('value')

    try:
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
               "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        for _ in range(60):
            if ev('typeof window.__l2play') == 'function':
                break
            ev(CUT)
            time.sleep(2)

        print('就绪: __l2play=%s' % ev('typeof window.__l2play'))

        # 逐个读 typeof（分批拼成一个表达式减少 CDP 往返）
        names = [n for _, n in exits]
        expr_parts = []
        for n in names:
            expr_parts.append("'%s':typeof window.%s" % (n, n))
        expr = "(function(){return JSON.stringify({%s})})()" % ','.join(expr_parts)
        raw = ev(expr)
        try:
            types = json.loads(raw)
        except Exception:
            print('解析失败:', str(raw)[:200])
            sys.exit(1)

        # 打印按行号排序的存在性地图
        print()
        print('=== 出口存在性地图（按源码行号）===')
        print('%-8s %-34s %s' % ('行号', '出口名', 'typeof'))
        prev = None
        for ln, name in exits:
            ty = types.get(name, '?')
            mark = ''
            if prev is not None and prev[1] == 'undefined' and ty != 'undefined':
                mark = '  ← 从 undefined 恢复'
            if prev is not None and prev[1] != 'undefined' and ty == 'undefined':
                mark = '  ★★★ 存在→undefined 分界'
            print('%-8d %-34s %s%s' % (ln, name, ty, mark))
            prev = (ln, ty)
    finally:
        try:
            ws.close()
        except Exception:
            pass
finally:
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
    try:
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % prof.replace('\\', '\\\\'))
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        pass
    shutil.rmtree(prof, ignore_errors=True)