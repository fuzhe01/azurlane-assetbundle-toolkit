"""自包含验证：用 exec 内联跑子脚本，浏览器在同一进程内保持存活。

## 为什么之前失败
```
run_verify_with_browser.py 用 subprocess.run 跑子脚本：
  subprocess 的 cwd/env 都正常，但**子脚本自己连 CDP**
  而父进程此刻还持有 chrome_tree 的 Job Object
  ⇒ 理论上应该能连，但实测子脚本报「无 CDP」
  ⇒ 可能是子进程启动时浏览器 target 还没建立
```

## 本轮改法
```
① 在同一进程内先等 gallery target 真的存在（不只是 CDP 端口通）
② 用 exec() 内联执行子脚本（共享同一解释器，不启新进程）
```
"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import chrome_tree  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

script = sys.argv[1] if len(sys.argv) > 1 else 'verify_hud_group3.py'
port = int(sys.argv[2]) if len(sys.argv) > 2 else 9797
model = sys.argv[3] if len(sys.argv) > 3 else 'aerbien_3'

prof = os.path.join(ROOT, '.diag', 'edge_inline_%d' % port)
os.makedirs(prof, exist_ok=True)
url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + model

cmd = [EDGE, '--remote-debugging-port=%d' % port,
       '--user-data-dir=' + prof,
       '--headless=new', '--disable-gpu',
       '--no-first-run', '--no-default-browser-check', url]

print('启动 Edge（端口 %d, model=%s）...' % (port, model))
proc = chrome_tree.launch(cmd)

# 等 CDP 端口
cdp_ok = False
for i in range(30):
    time.sleep(1)
    try:
        with urllib.request.urlopen(
                'http://127.0.0.1:%d/json/version' % port, timeout=2) as r:
            info = json.loads(r.read().decode('utf-8'))
        print('CDP 端口就绪 @%ds: %s' % (i + 1, info.get('Browser')))
        cdp_ok = True
        break
    except Exception:
        pass
if not cdp_ok:
    print('CDP 未就绪')
    sys.exit(3)

# 关键：等 gallery target 真的存在
print('等 gallery target 出现...')
page_ok = False
for i in range(40):
    time.sleep(1)
    try:
        with urllib.request.urlopen(
                'http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
            lst = json.loads(r.read().decode('utf-8'))
        gp = [t for t in lst if t.get('type') == 'page'
              and 'gallery_v2' in str(t.get('url', ''))]
        if gp:
            print('gallery target 就绪 @%ds: %s'
                  % (i + 1, str(gp[0].get('url'))[:60]))
            page_ok = True
            break
        if i % 8 == 0:
            allp = [(t.get('type'), str(t.get('url'))[:50]) for t in lst]
            print('  @%ds targets=%d %s' % (i + 1, len(lst), allp[:3]))
    except Exception as e:
        if i % 8 == 0:
            print('  @%ds list 失败: %s' % (i + 1, str(e)[:50]))
if not page_ok:
    print('gallery target 未出现')
    sys.exit(4)

print()
print('=' * 70)
print('内联执行 %s' % script)
print('=' * 70)
os.environ['AL_CDP_PORT'] = str(port)

sp = os.path.join(ROOT, 'scripts', 'diag', script)
src = open(sp, encoding='utf-8').read()

g = {'__name__': '__main__', '__file__': sp}
try:
    exec(compile(src, sp, 'exec'), g)
except SystemExit as e:
    print('子脚本 exit=%r' % (e.code,))
except Exception as e:
    import traceback
    traceback.print_exc()