"""一条命令内完成：启动 → 等 → 验证（不跨命令，避免进程被回收）。

## 为什么必须一条命令内做完
```
实测：Start-Process 启动的 Edge，在**父命令结束时被回收**
⇒ 「命令 A 启动 → 命令 B 验证」永远拿不到浏览器
⇒ 必须同进程内：chrome_tree.launch → sleep → 连接 → 断言
```

## 与之前失败版本的区别
```
① 用 chrome_tree.launch（Job Object 保活到本进程退出）
② 起后 sleep 60s（不连不问，避免加载期求值触发断连）
③ 连一次，低频采样
④ 就绪顺序：readyState=complete → 切 tab → 等 __l2ModelRef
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
import websocket  # noqa: E402
import chrome_tree  # noqa: E402

ROOT = r'D:\azurlane-assetbundle-toolkit'
CHROME = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 9900
MODEL = sys.argv[2] if len(sys.argv) > 2 else 'aerbien_3'

pass_ = 0
fail = 0


def chk(n, cond, ev_=''):
    global pass_, fail
    if cond:
        pass_ += 1
        print('  ok   %-54s %s' % (n, ev_))
    else:
        fail += 1
        print('  FAIL %-54s %s' % (n, ev_))


prof = os.path.join(ROOT, '.diag', 'edge_one%d' % PORT)
os.makedirs(prof, exist_ok=True)
# 精确清残留
subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
                "Where-Object { $_.CommandLine -like '*%s*' } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
                % prof.replace('\\', '\\\\')],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

url = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s&_t=%d' % (MODEL, int(time.time()))
print('启动（端口 %d）...' % PORT)
chrome_tree.launch([CHROME, '--headless=new', '--remote-debugging-port=%d' % PORT,
                    '--remote-allow-origins=*', '--user-data-dir=' + prof,
                    '--no-first-run', '--no-default-browser-check',
                    '--disable-background-timer-throttling',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1600,1000', url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print('等 60s（不连不问）...')
time.sleep(60)

ws = [None]
mid = [0]


def connect():
    for _ in range(30):
        try:
            tabs = json.load(urllib.request.urlopen(
                'http://127.0.0.1:%d/json' % PORT, timeout=3))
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
            return 'EVALERR ' + str(r['exceptionDetails'])[:110]
        return r.get('result', {}).get('value')
    except Exception as e:
        return 'CONNERR %s' % type(e).__name__


print('连接...')
if not connect():
    print('✗ 连不上')
    sys.exit(2)

# ① readyState
ok = False
for i in range(20):
    if ev('document.readyState') == 'complete':
        ok = True
        break
    time.sleep(2)
chk('前置①：readyState=complete', ok)

# ② 切 tab
cut = ev('(function(){var t=document.getElementById("mTabs");'
         'if(!t) return "no-mtabs";'
         'for(var i=0;i<t.children.length;i++){var c=t.children[i];'
         'if(c.dataset&&c.dataset.k==="live2d"){c.click();return "ok"}}'
         'return "nf"})()')
print('切 tab:', cut)
chk('前置②：切 live2d tab', cut == 'ok', str(cut))

# ③ 等模型
st = False
for i in range(24):
    time.sleep(3)
    if ev('(function(){try{return String(!!(window.__l2HudCollect&&window.__l2ModelRef&&window.__l2ModelRef()))}catch(e){return "E"}})()') == 'true':
        st = True
        print('  模型就绪 @%ds' % ((i + 1) * 3))
        break
chk('前置③：模型就绪', st)

if not st:
    print('\nSUMMARY pass=%d fail=%d' % (pass_, fail))
    sys.exit(1)

# ═══ palette 挂载等待（自查修正）═══
print()
print('=== palette 挂载等待（看门狗 1s 一次）===')
mounted = False
mj = {}
for i in range(15):
    mv = ev('(function(){try{'
            'var s=window.__l2HudCollect();'
            'return JSON.stringify({mountedFor:window.__l2PaletteMountedFor||null,'
            'want:window.__l2PaletteWant||null,skin:s?s.skinKey:""});'
            '}catch(e){return "{}"}})()')
    try:
        mj = json.loads(mv) if isinstance(mv, str) and mv.startswith('{') else {}
    except Exception:
        mj = {}
    if mj.get('mountedFor') and mj.get('mountedFor') == mj.get('want'):
        mounted = True
        print('  已挂载 @%ds mountedFor=%r' % (i + 1, mj.get('mountedFor')))
        break
    time.sleep(1)
if not mounted:
    print('  15s 内未挂载: %r' % mj)

# ═══ 取景 ═══
print()
print('=== 取景（view）===')
vw = ev('(function(){try{var s=window.__l2HudCollect();var v=s.view;'
        'if(!v) return JSON.stringify({err:"null"});'
        'return JSON.stringify({zoom:v.zoom,offX:v.offX,offY:v.offY,'
        'hasSet:(typeof v.set==="function")});'
        '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
print(' ', vw)
try:
    vj = json.loads(vw) if isinstance(vw, str) and vw.startswith('{') else {}
except Exception:
    vj = {}
chk('view① 可读', 'err' not in vj)
if 'err' not in vj:
    chk('view② 有 set(patch)', vj.get('hasSet') is True, 'hasSet=%r' % vj.get('hasSet'))
    if vj.get('hasSet'):
        st2 = ev('(function(){try{var s=window.__l2HudCollect();var v=s.view;'
                 'var b=v.zoom;var r1=v.set({zoom:1.5});'
                 'var a=window.__l2HudCollect().view.zoom;'
                 'var r2=window.__l2HudCollect().view.set({__bogus__:9});'
                 'var a2=window.__l2HudCollect().view.zoom;'
                 'try{window.__l2HudCollect().view.set({zoom:b})}catch(e){}'
                 'return JSON.stringify({b:b,r1:r1,a:a,r2:r2,a2:a2});'
                 '}catch(e){return JSON.stringify({err:String(e).slice(0,60)})}})()')
        print('  成对:', st2)
        try:
            sj = json.loads(st2) if isinstance(st2, str) and st2.startswith('{') else {}
        except Exception:
            sj = {}
        if 'err' not in sj:
            chk('view③ set({zoom:1.5}) 真改', sj.get('a') == 1.5,
                'b=%r a=%r' % (sj.get('b'), sj.get('a')))
            chk('view④ 阴性：非法 patch 拒绝且不改',
                sj.get('r2') is False and sj.get('a2') == sj.get('a'),
                'r2=%r a2=%r' % (sj.get('r2'), sj.get('a2')))

# ═══ palette 内容 ═══
print()
print('=== palette 内容 ===')
pal = ev('(function(){try{var s=window.__l2HudCollect();var p=s.palette;'
         'if(!p) return JSON.stringify({nullish:true});'
         'var vk=p.values?Object.keys(p.values):[];'
         'return JSON.stringify({axes:p.axes,axisIdsN:(p.axisIds||[]).length,'
         'valuesN:vk.length,count:p.count,form:p.form,'
         'mismatch:p.countMismatch,axisIds:p.axisIds});'
         '}catch(e){return JSON.stringify({err:String(e).slice(0,50)})}})()')
print(' ', pal)
try:
    pj = json.loads(pal) if isinstance(pal, str) and pal.startswith('{') else {}
except Exception:
    pj = {}

if pj.get('nullish'):
    # 🔴 自查修正：区分「真无调色板」vs「挂载失败」
    probe = ev('(function(){try{var m=window.__l2ModelRef&&window.__l2ModelRef();'
               'var core=m&&m.internalModel&&m.internalModel.coreModel;'
               'if(!core||!core.getParameterIndex) return JSON.stringify({err:"no-core"});'
               'var names=["touch_drag11","touch_drag12","touch_drag13","touch_drag14"];'
               'var hit=0;for(var i=0;i<names.length;i++){'
               'if(core.getParameterIndex(names[i])>=0) hit++;}'
               'return JSON.stringify({axisParams:hit});}'
               'catch(e){return JSON.stringify({err:"x"})}})()')
    print('  归因探针:', probe, ' 挂载状态:', mj)
    try:
        qj = json.loads(probe) if isinstance(probe, str) and probe.startswith('{') else {}
    except Exception:
        qj = {}
    axis_n = qj.get('axisParams', 0)
    if axis_n > 0:
        chk('palette 挂载失败（有 %d 个色轴参数但 palette=null）' % axis_n,
            False, 'mounted=%r' % mj.get('mountedFor'))
    else:
        chk('palette 诚实 null（该模型无 touch_drag11-14 色轴）', True, 'axisParams=0')
elif 'err' in pj:
    chk('palette 可读', False, str(pj.get('err')))
else:
    chk('palette① axes===axisIds 长度', pj.get('axes') == pj.get('axisIdsN'),
        'axes=%r ids=%r' % (pj.get('axes'), pj.get('axisIdsN')))
    chk('palette② count===values 键数', pj.get('count') == pj.get('valuesN'))
    chk('palette③ form==="full"', pj.get('form') == 'full')

try:
    ws[0].close()
except Exception:
    pass

print()
print('=' * 72)
print('SUMMARY pass=%d fail=%d' % (pass_, fail))
print('=' * 72)
sys.exit(0 if fail == 0 else 1)