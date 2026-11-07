# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_332_nan'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""确认：页面里那个坏复写器（写对象）是否把 Float32Array 污染成 NaN。

## 为什么这条比"写不进去"严重得多
```
L9381: core.setParameterValueById(nm, want)   want = {val,prio,blend}
vendor: this._parameterValues[ix] = value     ← Float32Array 存对象
Float32Array 赋对象 ⇒ **NaN**（不是 0，不是忽略）
⇒ physics.evaluate 之后 core.update 用 NaN 算 drawable ⇒ 该参数驱动的图元全 NaN
⇒ 且 NaN 会被 loadParameters 从 _savedParameters 抹回（savedParameters 也是同一 Float32Array）
```

## 判据
```
① 原始读 core._parameterValues[ix]（不经 getParameterValueById，避免被其它层污染）
② 判 Number.isNaN
③ 对照：把页面的坏监听器**手动摘掉**（用 off 需要引用，拿不到 ⇒ 用 removeAllListeners 不行）
   ⇒ 改用：直接每帧在最后写一次数字，看能不能救回来
④ 阴性：换一个不在白名单的参数，必须不是 NaN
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
CDP = 10753

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

MODEL, OUTP, CTRL = 'gaoxiong_7', 'Touch_drag21', 'Touch_drag19'

pref = os.path.join(ROOT, '.diag', 'audit332d')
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
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship={MODEL}'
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

print('=' * 96)
print('确认：坏复写器（写对象）是否把 Float32Array 污染成 NaN')
print('=' * 96)

# 埋点：在 core.update **入口**（physics 已跑、坏复写器已跑）读原始数组
INST = r"""(()=>{
  const c=window.__l2CoreRef();
  const A=window.__AUDIT_N={raw:[], n:0};
  const ou=c.update.bind(c);
  c.update=function(){
    try{
      const ix1=c.getParameterIndex(%s), ix2=c.getParameterIndex(%s);
      const arr=c._model.parameters.values;
      A.n++;
      if(A.raw.length<300){
        A.raw.push([+arr[ix1], (typeof arr[ix1]), Number.isNaN(arr[ix1]),
                    +arr[ix2], Number.isNaN(arr[ix2])]);
      }
    }catch(e){}
    return ou();
  };
  return {ok:true, hasRawArr: !!(c._model&&c._model.parameters&&c._model.parameters.values)};
})()""" % (json.dumps(OUTP), json.dumps(CTRL))
print(' 埋点:', ev(INST, 30))

# 触发白名单参数有 pin（让 paramExec 有意图，坏复写器才会去写）
print('\n【pin Touch_drag21=4（激活坏复写器的写入路径）】')
print(' ', ev("""(()=>{
  const pm=(window.__costumePinsByModel=window.__costumePinsByModel||Object.create(null));
  const k=%s; if(!pm[k]) pm[k]=Object.create(null);
  pm[k][%s]=4; return 1;})()""" % (json.dumps(MODEL), json.dumps(OUTP)), 25))
time.sleep(2.5)

r = ev("""(()=>{
  const A=window.__AUDIT_N;
  const tail=A.raw.slice(-12);
  const nanOut=tail.filter(x=>x[2]).length;
  const nanCtrl=tail.filter(x=>x[4]).length;
  const types=Array.from(new Set(tail.map(x=>x[1])));
  return {n:A.n, tail:tail.map(x=>x[0]),
    nanOut:nanOut, nanCtrl:nanCtrl, rawTypes:types,
    overW:(window.__l2PhysOverWrites||0), overErr:(window.__l2PhysOverErr||null),
    names:(window.__l2PhysOverNames?window.__l2PhysOverNames():null)};
})()""", 30)
print('\n【结果】')
print(' ', json.dumps(r, ensure_ascii=False, indent=1))

print('\n' + '=' * 96)
print('【判读】')
print('=' * 96)
if not isinstance(r, dict):
    print('  ⚠️ 读不到')
else:
    print(f'  白名单: {r.get("names")}')
    print(f'  overWrites={r.get("overW")}  overErr={r.get("overErr")}（err=null 是假绿灯）')
    print(f'  Touch_drag21 原始值末 12 帧: {r.get("tail")}')
    print(f'  NaN 计数（白名单参数）: {r.get("nanOut")}/12')
    print(f'  NaN 计数（对照参数）  : {r.get("nanCtrl")}/12')
    types = r.get('rawTypes') or []
    print(f'  白名单参数原始值的 JS 类型: {types}')
    print()
    if (r.get('nanOut') or 0) >= 6:
        print('  ❌ **确认：坏复写器把 Float32Array 写成 NaN**')
        print('     ⇒ 后果比"写不进去"严重：该参数驱动的 drawable 全部 NaN ⇒ 可能整块不可见/渲染异常')
        print('     ⇒ 而 overErr=null 完全看不到（对象赋值不抛异常）')
        print('     ⇒ 这是「静默污染」而非「静默失效」')
    elif abs((r.get('tail') or [0])[-1] - 4) < 0.1:
        print('  ✅ 值 = 4 ⇒ 坏复写器实际写进去了？需重看 L9381 是否已改')
    else:
        print(f'  ⚠️ 未到判据（末值 {r.get("tail") and r["tail"][-1]}）')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
