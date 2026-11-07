# -*- coding: utf-8 -*-
"""无头 Chrome + CDP 驱动 cg_export.html 导出 Spine setup-pose CG。
用法: py -3 scripts/diag/run_cg_export.py [--only a,b,c] [--size 2400] [--timeout 1800] [--extra 'k=v&k2=v2']
"""
import sys, os, json, time, subprocess, urllib.request, threading, re
sys.stdout.reconfigure(encoding='utf-8')
import websocket
import sys as _p_sys, os as _p_os
# ⚠️ 本文件在 scripts/diag/ 下，仓库根要**上溯三层**（scripts/diag/run_cg_export.py）。
# 原来只上溯两层再 join "scripts" ⇒ 得到 scripts/scripts ⇒ `import paths` 直接 ModuleNotFoundError
# （2026-10-05 修；脚本从 scripts/ 挪到 scripts/diag/ 时这行没跟着改）。
_AL_ROOT = _p_os.path.dirname(_p_os.path.dirname(_p_os.path.dirname(_p_os.path.abspath(__file__))))
_p_sys.path.insert(0, _p_os.path.join(_AL_ROOT, "scripts"))
import paths as P  # 仓库根与外部工具位置：见 scripts/paths.py（AL_ASSETS_ROOT 可覆盖）
import chrome_tree        # 整树清理：atexit + profile 回读（见该模块 docstring）
_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..')):
    _p = os.path.abspath(_p)
    if _p not in sys.path: sys.path.insert(0, _p)



def _chrome_fallback():
    raise SystemExit("找不到 Chrome/Edge：设环境变量 AL_CHROME 指向 chrome.exe 或 msedge.exe 再跑")

ROOT = _AL_ROOT
CHROME = P.CHROME.replace(os.sep, "/") or _chrome_fallback()
PORT = 9333
DEBUG_DIR = os.path.join(ROOT, '.diag', 'chrome_cg_export')

# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('run_cg_export'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
def arg(name, default=None):
    return sys.argv[sys.argv.index(name)+1] if name in sys.argv else default

only = arg('--only', '')
size = arg('--size', '2400')
timeout = int(arg('--timeout', '1800'))

url = f'http://127.0.0.1:8777/gallery_v2/cg_export.html?autostart=1&size={size}'
if only:
    url += '&only=' + only
extra = arg('--extra', '')   # 透传给导出页的额外 query，如 --extra 'animFrame=1'
if extra:
    url += '&' + extra
# ⚠️ 破 HTTP 缓存：本脚本复用固定的 DEBUG_DIR profile，浏览器会把
# `/gallery_v2/cg_export.html` 缓存住（只差 query 的 URL 命中同一条缓存）⇒
# **改了页面却导出旧结果**，且两次跑产物 md5 一模一样，极易误判成"改动无效果"
# （2026-10-05 实测踩到）。加个每次都不同的参数即可。
url += '&_t=' + str(int(time.time()))
if '--redo' in sys.argv:
    url += '&redo=1'

os.makedirs(DEBUG_DIR, exist_ok=True)
proc = chrome_tree.launch([
    CHROME, '--headless=new', f'--remote-debugging-port={PORT}',
    '--remote-allow-origins=*',
    f'--user-data-dir={DEBUG_DIR}', '--no-first-run', '--no-default-browser-check',
    '--disable-background-timer-throttling', '--enable-unsafe-swiftshader',
    '--use-angle=swiftshader', '--window-size=1280,900',
    url,
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def wait_ws():
    for _ in range(60):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json'))
            for t in tabs:
                if 'cg_export' in t.get('url', '') and t.get('webSocketDebuggerUrl'):
                    return t['webSocketDebuggerUrl']
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError('CDP 未就绪')

ws_url = wait_ws()
ws = websocket.create_connection(ws_url, timeout=30)
_id = 0
def ev(expr):
    global _id
    _id += 1
    ws.send(json.dumps({'id': _id, 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True}}))
    while True:
        m = json.loads(ws.recv())
        if m.get('id') == _id:
            return m.get('result', {}).get('result', {}).get('value')

t0 = time.time()
last = ''
terminal = ''
while time.time() - t0 < timeout:
    prog = ev("document.querySelector('#prog').textContent") or ''
    tail = ev("(function(){var l=document.querySelectorAll('#log div');return l.length?l[l.length-1].textContent:''})()") or ''
    line = f'{prog} | {tail[:110]}'
    if line != last:
        print(f'[{int(time.time()-t0):4d}s] {line}', flush=True)
        last = line
    if ('全部结束：' in tail) or ('已停止：' in tail):
        terminal = tail
        break
    time.sleep(2)
ws.close()
proc.terminate()
if not terminal:
    print('[FAIL] CG 导出超时；未读到最终汇总行')
    sys.exit(2)
match = re.search(r'完成(\d+)\s+跳过(\d+)\s+失败(\d+)', terminal)
if not match:
    print(f'[FAIL] CG 导出汇总格式异常：{terminal}')
    sys.exit(2)
done, skipped, failed = map(int, match.groups())
if terminal.startswith('已停止：'):
    print(f'[SUMMARY] CG 已停止：完成{done} 跳过{skipped} 失败{failed}')
    sys.exit(1)
print(f'[SUMMARY] CG 全部结束：完成{done} 跳过{skipped} 失败{failed}')
if failed:
    sys.exit(1)
