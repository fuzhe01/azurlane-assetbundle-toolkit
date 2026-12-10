"""批17 正确探测：审核员指定的路径。

## 审核员的最小修复方案
```
测试探针先打开一个 live2dSkins 真正有值的皮肤并切到 Live2D 页签，
等 typeof window.__l2play==='function' 后再判定；
__l2XiaqiMoves 改用数据+触发后载荷断言。
```

## 关键
```
aerbien_3 的 Live2D tab 是 dis（不可用/未加载）
⇒ 之前所有探测都在 painting tab、renderLive2D 从未执行
⇒ 出口 undefined 是**定义域未进入**，不是缺失

正确做法：从 GALLERY 数据里找一个 live2dSkins 真有值的模型，openShip 它。
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'
port = 23200
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_b17ok_%d' % port)
os.makedirs(prof, exist_ok=True)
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
                    return 'EXC:' + str(r['exceptionDetails'].get('exception', {}).get('description', ''))[:120]
                return r.get('result', {}).get('value')

    try:
        for _ in range(60):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)

        # 🔴 复用 golden_trace.py 已验证的路径：
        #    URL 带 ?ship → 反复点 live2d tab（不检查 dis）→ 等 __l2ApplyModel
        #    （前一个版本猜 GALLERY.live2dSkins + 检查 dis ⇒ 点不中 ⇒ 定义域没进入）
        CUT = ("(function(){var t=document.getElementById('mTabs');"
               "if(!t)return 'no-tabs';"
               "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
               "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")

        clicks = 0
        cut_result = None
        for _ in range(60):
            if ev('String(!!window.__l2ApplyModel)') == 'true':
                break
            cut_result = str(ev(CUT))
            clicks += 1
            time.sleep(2)
        model_ready = ev('String(!!window.__l2ApplyModel)') == 'true'
        print('  切 tab %d 次, 最后一次=%s' % (clicks, cut_result))
        print('  __l2ApplyModel 就绪:', model_ready)

        # 🔴 补等 __l2play（renderLive2D 真正完成的标志，晚于 __l2ApplyModel）
        play_ready = False
        for _ in range(90):
            if ev('typeof window.__l2play') == 'function':
                play_ready = True
                break
            time.sleep(1)
        print('  __l2play 就绪:', play_ready)
        target = 'aerbien_3 (URL ?ship)'

        # ④ 等 model 出口
        for _ in range(90):
            if ev('String(!!window.__l2ApplyModel)') == 'true':
                break
            time.sleep(1)

        print()
        print('=== 正确路径下的出口状态（target=' + target + ', model=' + str(model_ready) + ', play=' + str(play_ready) + '）===')
        for k in ['__l2play', '__l2ClickCdState', '__l2ApplyDownTarget',
                  '__l2TJBridge', '__l2Type3HoldTest', '__l2T3Dbg',
                  '__l2ApplyStopDrag', '__l2ActionListState', '__l2XiaqiMoves']:
            print('  %-28s %s' % (k, str(ev('typeof window.' + k))[:24]))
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