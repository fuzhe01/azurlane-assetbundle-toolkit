"""最简方案：启动 → 等 70s（不连）→ 连一次 → 读一次。

## 为什么换这个策略
```
前几版都是"连上就轮询"，而页面加载期（实测 41~43s 才 complete）里
每次 Runtime.evaluate 都可能撞上执行上下文销毁 ⇒ ConnectionReset
⇒ 重连后又是加载期 ⇒ 无限循环（实测 523s 未就绪）

技能里也写了：「页面级就绪 ≠ 模型级就绪」，加载期不该高频求值。
```

## 本脚本
```
① 启动浏览器（带全部正确参数）
② sleep 70s  ← 不连、不问，纯等
③ 连上去
④ 连一次读一次，失败就重连后重读（低频，最多 10 次，每次间隔 5s）
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
CHROME = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

pass_ = 0
fail = 0


def chk(n, cond, ev_=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-52s %s' % (n, ev_))
    else:
        fail += 1
        print('  FAIL %-52s %s' % (n, ev_))


ap = argparse.ArgumentParser()
ap.add_argument('--model', default='aerbien_3')
ap.add_argument('--port', type=int, default=9840)
ap.add_argument('--wait', type=int, default=70)
a = ap.parse_args()

prof = os.path.join(ROOT, '.diag', 'edge_g3q%d' % a.port)
os.makedirs(prof, exist_ok=True)
ps_kill = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
           "Where-Object { $_.CommandLine -like '*%s*' } | "
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
           % prof.replace('\\', '\\\\'))
subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps_kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

url = '%s?ship=%s&_t=%d' % (BASE, a.model, int(time.time() * 1000))
print('启动 Edge（端口 %d）...' % a.port)
chrome_tree.launch([CHROME, '--headless=new',
                    '--remote-debugging-port=%d' % a.port,
                    '--remote-allow-origins=*',
                    '--user-data-dir=' + prof,
                    '--no-first-run', '--no-default-browser-check',
                    '--disable-background-timer-throttling',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1600,1000', url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print('等 %ds（页面加载 + 模型挂载，不连不问）...' % a.wait)
for i in range(a.wait):
    time.sleep(1)
    if (i + 1) % 20 == 0:
        print('  %ds' % (i + 1))

ws = [None]
mid = [0]


def connect():
    for _ in range(30):
        try:
            tabs = json.load(urllib.request.urlopen(
                'http://127.0.0.1:%d/json' % a.port, timeout=3))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                if ws[0]:
                    try:
                        ws[0].close()
                    except Exception:
                        pass
                ws[0] = websocket.create_connection(tt[0], timeout=30, max_size=None)
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def ev(expr):
    mid[0] += 1
    try:
        ws[0].settimeout(30)
        ws[0].send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                               'params': {'expression': expr, 'returnByValue': True,
                                          'awaitPromise': True}}))
        m = json.loads(ws[0].recv())
        r = m.get('result', {})
        if r.get('exceptionDetails'):
            return 'EVALERR ' + str(r['exceptionDetails'])[:120]
        return r.get('result', {}).get('value')
    except Exception as e:
        return 'CONNERR %s' % type(e).__name__


print('连接...')
if not connect():
    print('✗ 连不上')
    sys.exit(2)
print('已连接，开始低频采样（最多 10 次，间隔 5s）')

# ① 等 readyState=complete
print('等 readyState=complete...')
rs_ok = False
for i in range(20):
    rs = ev('document.readyState')
    if rs == 'complete':
        rs_ok = True
        print('  complete @%ds' % (i * 3))
        break
    time.sleep(3)
chk('前置①：document.readyState=complete', rs_ok)

# ② 切 live2d tab（必须先切 —— renderLive2D 只在切 tab 时调用）
# 🔴 2026-12-10 关键修正：原来顺序是「等 __l2ModelRef → 切 tab」⇒ 死锁
print('切 live2d tab（触发 renderLive2D）...')
cut = ev('(function(){var t=document.getElementById("mTabs");'
         'if(!t) return "no-mtabs";'
         'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
         'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}'
         'return "nf"})()')
print('  切 tab 结果:', cut)
chk('前置②：live2d tab 切换成功', cut in ('ok',), str(cut))

# ③ 再等 __l2ModelRef（模型挂载）
state = False
for i in range(24):
    time.sleep(5)
    flag = ev('(function(){try{return String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))}catch(e){return "E"}})()')
    if i % 4 == 0:
        print('  [%ds] flag=%r' % ((i + 1) * 5, flag))
    if flag == 'true':
        state = True
        print('  模型就绪 @%ds' % ((i + 1) * 5))
        break

chk('前置③：模型就绪（%s）' % a.model, state is True)

if state is True:
    # 再等 behavior 缓存
    for _ in range(20):
        time.sleep(1)
        try:
            v = ev('(function(){try{var s=window.__l2HudCollect();'
                   'return String(!!(s&&window.__l2Behavior&&window.__l2Behavior(s.skinKey)))}'
                   'catch(e){return "false"}})()')
            if v == 'true':
                break
        except Exception:
            pass

    print()
    print('=== 取景（view）===')
    vw = ev('(function(){try{'
            'var s=window.__l2HudCollect();var v=s.view;'
            'if(!v) return JSON.stringify({err:"null"});'
            'return JSON.stringify({zoom:v.zoom,offX:v.offX,offY:v.offY,'
            'dragScale:v.dragScale,scale:v.scale,'
            'zoomIsNum:(typeof v.zoom==="number"),'
            'offXIsNum:(typeof v.offX==="number"),'
            'offYIsNum:(typeof v.offY==="number"),'
            'hasSet:(typeof v.set==="function")});'
            '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', vw)
    try:
        vj = json.loads(vw) if isinstance(vw, str) and vw.startswith('{') else {}
    except Exception:
        vj = {}
    chk('view① 可读', 'err' not in vj, str(vj.get('err', '')))
    if 'err' not in vj:
        chk('view② zoom/offX/offY 都是数字',
            vj.get('zoomIsNum') and vj.get('offXIsNum') and vj.get('offYIsNum'),
            'zoom=%r offX=%r offY=%r' % (vj.get('zoom'), vj.get('offX'), vj.get('offY')))
        chk('view③ 默认 zoom===1', vj.get('zoom') == 1)
        chk('view④ 默认 offX/offY===0',
            vj.get('offX') == 0 and vj.get('offY') == 0)
        chk('view⑤ 有 set(patch)（对齐 SIREN:210）', vj.get('hasSet') is True,
            'hasSet=%r' % vj.get('hasSet'))

    print()
    print('=== 调色板 ===')
    pal = ev('(function(){try{'
             'var s=window.__l2HudCollect();var p=s.palette;'
             'if(!p) return JSON.stringify({nullish:true});'
             'var vk=p.values?Object.keys(p.values):[];'
             'return JSON.stringify({axes:p.axes,axisIdsN:(p.axisIds||[]).length,'
             'valuesN:vk.length,count:p.count,form:p.form,mismatch:p.countMismatch});'
             '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
    print(' ', pal)
    try:
        pj = json.loads(pal) if isinstance(pal, str) and pal.startswith('{') else {}
    except Exception:
        pj = {}
    if pj.get('nullish'):
        chk('palette 诚实：无调色板时返回 null', True, 'null')
    elif 'err' not in pj:
        chk('palette① axes===axisIds 长度', pj.get('axes') == pj.get('axisIdsN'),
            'axes=%r ids=%r' % (pj.get('axes'), pj.get('axisIdsN')))
        chk('palette② count===values 键数', pj.get('count') == pj.get('valuesN'),
            'count=%r values=%r' % (pj.get('count'), pj.get('valuesN')))
        chk('palette③ form==="full"', pj.get('form') == 'full')

try:
    ws[0].close()
except Exception:
    pass

print()
print('=' * 70)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 70)
sys.exit(0 if fail == 0 else 1)