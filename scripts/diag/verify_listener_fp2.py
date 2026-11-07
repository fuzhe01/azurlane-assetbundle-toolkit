# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_listener_fp2'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""beforeModelUpdate 身份枚举（修正版：用 EventEmitter3 的 `listeners()` 取裸函数）。

## 上一版为什么全显示 anon(len=15)
`_events[name]` 存的是 `{fn, context, once}` **对象**（或这种对象的数组），
`String(对象)` = `"[object Object]"` = **正好 15 字符** ⇒ 全被我的指纹误判成 anon。
EventEmitter3 自带 `listeners(name)`（pixi.min.js 内 `a.prototype.listeners`）返回**裸函数数组**
⇒ 用它才能做真指纹。

## 判据
```
① 基线：listeners('beforeModelUpdate') 逐个取 fn.toString() 特征
   已知四个注册点：
     · 视线跟随（匿名内联箭头，含 LOOK_DEFAULT / __l2LookTableNow）
     · _physOver（含 _physOverNames）—— my.off 有 off
     · _pinT（含 _pins）—— BASE_PINS={} ⇒ 从不注册
     · _frz（含 /Hand/i）—— 仅 ?freezehand
② 切船后回数旧实例 ⇒ 看剩下谁 ⇒ 剩下的就是泄漏
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10764

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

pref = os.path.join(ROOT, '.diag', 'a_fp2')
os.makedirs(pref, exist_ok=True)
pe = pref.replace('\\', '\\\\')
kill = ("$ErrorActionPreference='SilentlyContinue';"
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={pref}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--disable-background-timer-throttling',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=ougen_8'
                    f'&_t={int(time.time()*1000)}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

ws = None
for _ in range(90):
    try:
        tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
        tt = [x['webSocketDebuggerUrl'] for x in tabs
              if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
        if tt:
            ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
            break
    except Exception:
        pass
    time.sleep(0.5)
if ws is None:
    print('✗ CDP 连不上')
    sys.exit(2)

mid = [0]


def ev(expr, t=90):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True,
                                   'awaitPromise': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = m.get('result', {})
            if r.get('exceptionDetails'):
                det = (r['exceptionDetails'] or {}).get('exception') or {}
                return {'__EXC': str(det.get('description') or '')[:220]}
            return r.get('result', {}).get('value')
    return None


for _ in range(90):
    time.sleep(0.8)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "const c=window.__l2CoreRef?window.__l2CoreRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel&&c);})()", 25) is True:
        break
time.sleep(3.5)

FP = r"""
const fp=(f)=>{
  try{
    if(typeof f!=='function') return 'NOT_FN:'+String(f).slice(0,24);
    const s=String(f);
    if(f.____sent) return 'SENTINEL';
    if(s.indexOf('_physOverNames')>=0) return 'PHYS_OVER';
    if(s.indexOf('LOOK_DEFAULT')>=0||s.indexOf('__l2LookTableNow')>=0) return 'LOOK_FOLLOW';
    if(s.indexOf('/Hand/i')>=0||s.indexOf('freezehand')>=0) return 'HAND_FRZ';
    if(s.indexOf('_pins')>=0) return 'PIN_T';
    if(s.indexOf('stateApply')>=0) return 'STATE_APPLY';
    const nm=(f.name||'').trim();
    return (nm? nm : 'anon')+'|len='+s.length+'|head='+s.slice(0,32).replace(/\s+/g,' ');
  }catch(e){ return 'ERR'; }
};
"""

print('=' * 96)
print('beforeModelUpdate 身份枚举（listeners() 裸函数版）')
print('=' * 96)

# ⓪ 用 listeners() 读基线 + 挂哨兵（哨兵用带标记属性识别）
r0 = ev("""(()=>{
%s
  const im=window.__l2ModelRef().internalModel;
  window.__OLD3=im;
  /* 先读**未挂哨兵**的真实基线 */
  const base = (typeof im.listeners==='function')? im.listeners('beforeModelUpdate') : null;
  const baseFps = base? base.map(fp) : ['NO_listeners_method'];
  const st=(im._events||{})['beforeModelUpdate'];
  const rawShape = st===undefined? 'MISSING' : (Array.isArray(st)? 'array('+st.length+')' : ('obj keys='+Object.keys(st).join(',')));
  /* 再挂哨兵 */
  const sent=function sentinel3(){}; sent.____sent=true;
  window.__S3=sent;
  im.on('beforeModelUpdate', sent);
  const after = im.listeners('beforeModelUpdate');
  return {listenersMethod: (typeof im.listeners==='function'),
    baseN: base? base.length : null, baseFps: baseFps,
    rawEventsShape: rawShape,
    afterN: after.length, afterFps: after.map(fp)};
})()""" % FP, 30)
print('\n【⓪ 基线（未挂哨兵）+ 挂哨兵后】')
print(' ', json.dumps(r0, ensure_ascii=False, indent=1))

print('\n【① 切船】')
SW = r"""(()=>{
  const cards=[...document.querySelectorAll('.card')];
  for(const c of cards){
    const py=(c.querySelector('.py')||{}).textContent||'';
    if(String(py).indexOf('antu')==0){ c.click(); return 'clicked'; }
  }
  return 'NO_CARD';
})()"""
print(' ', ev(SW, 30))
time.sleep(5.0)

print('\n【② 回数旧实例】')
r2 = ev("""(()=>{
%s
  const im=window.__OLD3; if(!im) return {err:'no ref'};
  const L = im.listeners('beforeModelUpdate');
  return {destroyed:!!im.destroyed, n:L.length, fps:L.map(fp)};
})()""" % FP, 30)
print(' ', json.dumps(r2, ensure_ascii=False, indent=1))

print('\n' + '=' * 96)
print('【判读】')
print('=' * 96)
if not isinstance(r0, dict) or not isinstance(r2, dict):
    print('  ⚠️ 读不到')
else:
    base = r0.get('baseFps') or []
    print(f'  源码看到的注册点固定为 4 个候选，实测基线（不含哨兵）n={r0.get("baseN")}')
    print(f'  基线身份: {base}')
    print()
    print(f'  切船后旧实例 n={r2.get("n")}  身份: {r2.get("fps")}   destroyed={r2.get("destroyed")}')
    left = [x for x in (r2.get('fps') or []) if x != 'SENTINEL']
    print(f'  残留（去掉哨兵）: {left}')
    if not left:
        print('  ✅ 全部摘干净')
    else:
        print(f'  ❌ 残留 {len(left)} 个 ⇒ 泄漏')
        if any('LOOK_FOLLOW' in str(x) for x in left):
            print('     · LOOK_FOLLOW 泄漏（L4972 匿名内联箭头，my.off 无对应 off）')
        if any('PHYS_OVER' in str(x) for x in left):
            print('     · PHYS_OVER 泄漏（具名了但 off 没生效？）')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
