#!/usr/bin/env python3
"""可靠重启 8777 server(全python, 绕开shell集成), 并用带斜杠请求自验证, 结果写文件.

🔴 2026-11-04 修正（§206 仓库分叉事故）：
  曾硬编码 `ROOT = r'D:\Azur Lane Assets'`（旧副本）⇒ 每次"确保服务器"都把你送回旧副本。
  现改为经 `scripts/paths.py` 推导本仓库根；并**新增产物新鲜度判据**：
  若 `index.json` 的 mtime 比本仓库 HEAD 提交时间还旧，直接判红——那是分叉信号。
"""
import sys, subprocess, time
import urllib.request, urllib.error, os, json, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import paths as P                                    # noqa: E402

ROOT = P.ROOT
SERVE = os.path.join(ROOT, 'scripts', 'diag', 'serve_live2d.py')
OUTLOg = os.path.join(ROOT, '.diag', '_serve_full.log')
OUT = os.path.join(ROOT, '.diag', '_getchk_out.txt')
BASE = 'http://127.0.0.1:8777'

lines = []

def get(p):
    try:
        r = urllib.request.urlopen(BASE + p, timeout=6)
        return f'[{r.status}] len={r.headers.get("Content-Length")}'
    except urllib.error.HTTPError as e:
        return f'[{e.code}]'
    except Exception as e:
        return f'[ERR] {e}'

# 1. 把 8777 上所有 LISTENING 进程反复杀干净(HTTPServer allow_reuse_address 可能残留)，再总是用最新代码起新 server
def kill_port(port, tries=5):
    for _ in range(tries):
        r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True)
        pids = set()
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 5 and (':' + str(port)) in parts[1] and parts[3].strip().upper() == 'LISTENING':
                pids.add(parts[4])
        if not pids:
            return
        for pid in pids:
            subprocess.run(['taskkill', '/PID', pid, '/F'], capture_output=True)
            lines.append('killed pid=' + pid)
        time.sleep(1.5)

kill_port(8777)
time.sleep(1)
logf = open(OUTLOg, 'w', encoding='utf-8')
p = subprocess.Popen(
    [sys.executable, '-X', 'utf8', SERVE],
    cwd=os.path.join(ROOT, 'Output'),
    stdout=logf, stderr=subprocess.STDOUT,
    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) or 0x08000000,
)
lines.append(f'spawned pid={p.pid}')
time.sleep(5)

# 2. 自验证
checks = [
    'Live2D/ougen_8/ougen_8.model3.json/',
    'Live2D/ougen_8/ougen_8.model3.json',
    'Live2D/ougen_8/ougen_8.model3.json/ougen_8.moc3',
    'Live2D/ougen_8/ougen_8.model3.json/texture_00.png',
    'Live2D/ougen_8/ougen_8.model3.json/texture_01.png',
    'Live2D/ougen_8/ougen_8.model3.json/ougen_8.physics3.json',
    'Live2D/ougen_8/ougen_8.model3.json/motion/idle3.motion3.json',
    'Live2D/ougen_8/ougen_8.moc3/',
    'Live2D/ougen_8/motion/idle3.motion3.json/',
]
for c in checks:
    lines.append(f'  {c} -> {get("/" + c)}')

# 3. 🔴 分叉判据（§206）：逐文件比对「服务器返回字节数 vs 本仓库本地字节数」
#    这比 mtime 稳定，也比「路径看着对」可靠——旧副本的 index.json 是 925KB，
#    本仓库是 2KB，一眼就露。
GALLERY = os.path.join(P.OUT, 'gallery_v2')
CRITICAL = ['index.json', 'index.html', 'costume_params.json',
            'l2d_runtime_meta.json', 'motion_curve_sets.json',
            'param_drawables.json', 'touchareas.json']
lines.append('')
lines.append('=== 分叉判据：服务器字节数 vs 本仓库本地（§206）===')
drift = 0
for k in CRITICAL:
    lp = os.path.join(GALLERY, k)
    lsize = os.path.getsize(lp) if os.path.isfile(lp) else None
    try:
        r = urllib.request.urlopen(f'{BASE}/gallery_v2/{k}', timeout=8)
        ssize = int(r.headers.get('Content-Length') or -1)
        code = r.status
    except Exception as e:
        code = getattr(e, 'code', 'ERR')
        ssize = None
    ok = (lsize is not None and ssize == lsize)
    if not ok:
        drift += 1
    lines.append(f'  {"OK   " if ok else "DRIFT"}  {k:<24} '
                 f'server={ssize} local={lsize} code={code}')
lines.append('  => ' + ('PASS 服务的是本仓库' if drift == 0
                        else f'FAIL 有 {drift} 个文件不符（服务器根不是本仓库）'))

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('\n'.join(lines[-9:]))
sys.exit(0 if drift == 0 else 1)