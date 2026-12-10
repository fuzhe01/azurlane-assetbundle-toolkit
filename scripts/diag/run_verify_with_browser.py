"""自包含 CDP 验证运行器：启动浏览器 → 跑验证 → 清理，全在一个进程内。

## 为什么必须自包含
```
实测：Start-Process / 独立 py 进程启动的 Edge
      在**父命令结束时被清理**（宿主回收子进程树）
⇒ 必须把「启动浏览器 + 跑验证」放在同一个 py 进程内
⇒ 这也是 chrome_tree.launch 的设计意图（Job Object 保活到父进程退出）
```

## 用法
```
py -3 scripts/diag/run_verify_with_browser.py verify_hud_group3.py
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import chrome_tree  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

if len(sys.argv) < 2:
    print('用法: py -3 scripts/diag/run_verify_with_browser.py <verify_xxx.py> [port]')
    sys.exit(2)

script = sys.argv[1]
port = int(sys.argv[2]) if len(sys.argv) > 2 else 9795
prof = os.path.join(ROOT, '.diag', 'edge_runner_%d' % port)
os.makedirs(prof, exist_ok=True)

url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3'
cmd = [EDGE,
       '--remote-debugging-port=%d' % port,
       '--user-data-dir=' + prof,
       '--headless=new', '--disable-gpu',
       '--no-first-run', '--no-default-browser-check',
       url]

print('启动 Edge（端口 %d）...' % port)
proc = chrome_tree.launch(cmd)

ok = False
for i in range(30):
    time.sleep(1)
    try:
        with urllib.request.urlopen(
                'http://127.0.0.1:%d/json/version' % port, timeout=2) as r:
            info = json.loads(r.read().decode('utf-8'))
        print('CDP 就绪 @%ds: %s' % (i + 1, info.get('Browser')))
        ok = True
        break
    except Exception:
        pass

if not ok:
    print('CDP 未就绪，退出')
    sys.exit(3)

# 给页面一点时间加载
time.sleep(3)

print()
print('=' * 70)
print('跑 %s（端口 %d）' % (script, port))
print('=' * 70)

sp = os.path.join(ROOT, 'scripts', 'diag', script)
if not os.path.isfile(sp):
    print('脚本不存在:', sp)
    sys.exit(4)

# 传端口给脚本（脚本的 PORTS 里已包含多个，这里用环境变量兜底）
env = dict(os.environ)
env['AL_CDP_PORT'] = str(port)
r = subprocess.run([sys.executable, sp], cwd=ROOT, env=env,
                   capture_output=True, text=True,
                   encoding='utf-8', errors='replace')
out = (r.stdout or '') + (r.stderr or '')
print(out[-6000:])
print()
print('exit=%d' % r.returncode)
sys.exit(r.returncode)