"""多模型验证 view.set 修复（零 CDP 通道 + 正确清理）。

## 2026-12-10 审核后重写（audit-zerocdp 判 REJECT）
```
原版的三个错：
① 裸 subprocess.Popen（违反 AGENTS.md：必须走 chrome_tree.launch）
② proc.kill() 在 taskkill /T 之前 ⇒ 父死了 /T 找不到子节点 ⇒ 子进程 100% 泄漏
   实测泄漏 20 个（edge_multi_19101 ×11 + edge_multi_19401 ×9）
③ 不落盘、断言集不固定（8 vs 11 条）⇒ 跨模型汇总无意义
```

## 本版
```
· 一律 chrome_tree.launch（Job Object 内核级兜底 + 按 profile 清残留 + 回读确认）
· 每个模型的结果落盘 .diag/selftest_multi_<ts>.json
· 端口 = 基址 + i（文档明写，避免「以为在 19100 实际 19101」）
· 结果含 title（便于核对降级逻辑）
```
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket      # websocket-client
import chrome_tree    # 项目统一的浏览器启动/回收出口

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

ap = argparse.ArgumentParser()
ap.add_argument('--models',
                default='aerbien_3,wuzang_3,feiteliekaer_4',
                help='逗号分隔。默认三个：前两个有调色板（BANZI+色轴），'
                     '第三个无调色板（用于验证「诚实 null」路径）')
ap.add_argument('--port', type=int, default=19600,
                help='基址；第 i 个模型实际用 --port + i（文档明写，勿混淆）')
ap.add_argument('--timeout', type=int, default=220, help='单模型最长等待秒数')
a = ap.parse_args()

models = [m.strip() for m in a.models.split(',') if m.strip()]

# 前置：静态服务器必须在
try:
    with urllib.request.urlopen(BASE, timeout=5) as r:
        if r.status != 200:
            raise RuntimeError('status=%s' % r.status)
    print('✅ 静态服务器 %s 可用' % BASE.split('/gallery')[0])
except Exception as e:
    print('❌ 静态服务器不可用（%s）' % BASE)
    print('   先启动：py -3 scripts/diag/ensure_servers.py  或 .diag/_srv.py')
    print('   原因:', str(e)[:120])
    sys.exit(3)

if not os.path.isfile(EDGE):
    print('❌ Edge 不存在:', EDGE)
    sys.exit(3)

ts = time.strftime('%Y%m%d_%H%M%S')
dump_path = os.path.join(ROOT, '.diag', 'selftest_multi_%s.json' % ts)


def kill_tree(proc, prof):
    """先 taskkill /T（父还活着才能遍历树），再回读确认，最后删 profile。"""
    try:
        subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=20)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    # 回读：按 profile 精确匹配残留（AGENTS.md：判据落在回读上，不落 taskkill 退出码）
    try:
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % prof.replace('\\', '\\\\'))
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        pass
    for _ in range(3):
        shutil.rmtree(prof, ignore_errors=True)
        if not os.path.isdir(prof):
            break
        time.sleep(1)


def one(model, port):
    prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_multi_%d' % port)
    os.makedirs(prof, exist_ok=True)
    url = '%s?ship=%s&selftest=1&_t=%d' % (BASE, model, int(time.time()))

    # 走 chrome_tree.launch（Job Object + 启动前按 profile 清残留）
    proc = chrome_tree.launch(
        [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
         '--remote-allow-origins=*', '--user-data-dir=' + prof,
         '--no-first-run', '--no-default-browser-check',
         '--noerrdialogs', '--do-not-de-elevate',
         '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
         '--window-size=1600,1000', url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    out = None
    try:
        # 等 target
        for _ in range(40):
            time.sleep(1)
            try:
                with urllib.request.urlopen(
                        'http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                    lst = json.loads(r.read().decode('utf-8'))
                if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                    break
            except Exception:
                pass

        deadline = time.time() + a.timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                        'http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                    lst = json.loads(r.read().decode('utf-8'))
                gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
                      and x.get('webSocketDebuggerUrl')]
                if gp:
                    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'],
                                                     timeout=15, max_size=None)
                    try:
                        expr = (
                            "(function(){"
                            "var e=document.getElementById('__selftest_out');"
                            "var t=document.title;"
                            "return t+String.fromCharCode(10)+'@@@'+String.fromCharCode(10)"
                            "+(e?e.textContent:'')})()")
                        ws.send(json.dumps({'id': 1, 'method': 'Runtime.evaluate',
                                            'params': {'expression': expr,
                                                       'returnByValue': True}}))
                        while True:
                            m = json.loads(ws.recv())
                            if m.get('id') == 1:
                                v = m.get('result', {}).get('result', {}).get('value') or ''
                                # 🔴 2026-12-10 审核修：原来 `if '@@@' in v` 就成功
                                #   而表达式恒为 title + '@@@' + body
                                #   ⇒ <pre> 还不存在时 body=''，v 仍含 '@@@'
                                #   ⇒ 立刻 break，拿到空结果（实测 t+8s 就退出）
                                #   必须要求 **body 非空** 才算成功
                                _sep2 = chr(10) + '@@@' + chr(10)
                                if _sep2 in v:
                                    _parts = v.split(_sep2, 1)
                                    if len(_parts) == 2 and _parts[1].strip():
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
    finally:
        kill_tree(proc, prof)
    return out


print('多模型验证（零 CDP 通道 + chrome_tree 清理）')
print('模型:', ', '.join(models))
print('端口:', ', '.join(str(a.port + i) for i in range(1, len(models) + 1)))
print('=' * 76)

results = []
for i, m in enumerate(models, 1):
    port = a.port + i
    print()
    print('[%d/%d] %s (port %d) ...' % (i, len(models), m, port))
    raw = one(m, port)
    if not raw:
        print('  ✗ 超时未拿到结果')
        results.append({'model': m, 'port': port, 'status': 'timeout'})
        continue

    sep = chr(10) + '@@@' + chr(10)
    title, body = ('', raw)
    if sep in raw:
        p = raw.split(sep, 1)
        title, body = p[0], p[1]

    try:
        R = json.loads(body)
    except Exception:
        print('  ✗ JSON 解析失败:', body[:150])
        results.append({'model': m, 'port': port, 'status': 'parse',
                        'title': title, 'raw_head': body[:300]})
        continue

    np_ = len(R.get('pass') or [])
    nf = len(R.get('fail') or [])
    info = R.get('info') or {}
    fails = [x.get('n') for x in (R.get('fail') or [])]
    print('  title: %s' % title[:180])
    print('  pass=%d fail=%d  wait=%ss  k=%r'
          % (np_, nf, info.get('waitSec'), (info.get('applyDbg') or {}).get('k')))
    if fails:
        print('  fail:', fails)
    results.append({'model': m, 'port': port, 'status': 'ok',
                    'title': title, 'pass': np_, 'fail': nf,
                    'failNames': fails, 'info': info})

# 落盘（审核员指出 multi 版原来不落盘）
io.open(dump_path, 'w', encoding='utf-8', newline='\n').write(
    json.dumps({'ts': ts, 'models': models, 'basePort': a.port,
                'results': results}, ensure_ascii=False, indent=1))

print()
print('=' * 76)
print('汇总')
print('=' * 76)
print('  %-20s %5s %5s %6s  %s' % ('模型', 'port', 'pass', 'fail', '备注'))
allok = True
for r in results:
    if r['status'] != 'ok':
        print('  %-20s %5d %5s %5s  %s' % (r['model'], r['port'], '-', '-', r['status']))
        allok = False
    else:
        note = '' if r['fail'] == 0 else str(r['failNames'])
        print('  %-20s %5d %5d %6d  %s'
              % (r['model'], r['port'], r['pass'], r['fail'], note))
        if r['fail'] != 0:
            allok = False

print()
print('落盘:', dump_path)
print('结论:', '✅ 全部通过' if allok else '⚠️ 有未通过')
sys.exit(0 if allok else 1)