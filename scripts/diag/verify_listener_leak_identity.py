# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）
try:
    import probe_guard
    if not probe_guard.ensure_single('verify_listener_leak_identity'):
        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')
        raise SystemExit(2)
except SystemExit:
    raise
except Exception:
    pass
"""§323 实效验证（身份级判定，避免把「剩哨兵」误判成「stateApply 没摘」）。

## 上一版判错在哪
上一版看到 `afterMotionUpdate` 从 2 变 1、键还在，就判「没摘掉」。
但那 1 个**可能正是我自己挂的哨兵** ⇒ 计数下降恰恰是 off 生效的证据。
⇒ 必须做**身份枚举**：把监听数组逐项与本探针持有的哨兵函数做 `===` 比较。

## 判据
```
⓪ 仪器：挂哨兵后 afterMotionUpdate 必须是 2；旧实例必须 destroyed=true
① 阴性对照（区分力）：beforeModelUpdate 必须残留 ≥1
   （`_pinT` / `_frz` 两个注册点代码里没有 off ⇒ 必然泄漏）
② 主判据：切换后 afterMotionUpdate 的监听器里
   · **不再包含 stateApply**（无法直接引用，用排除法：只剩哨兵即等价）
   · 且**仍包含哨兵**（证明键没被整批清）
   ⇒ 即：数组长度 == 1 且 该元素 === window.__AUDIT_SENTINEL
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'audit323d')
PORT = int(os.environ.get('GALLERY_PORT', '8778'))
CDP = 10664

sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import chrome_tree  # noqa: E402
import websocket  # noqa: E402
import paths as P  # noqa: E402

os.makedirs(PREF, exist_ok=True)
pe = PREF.replace('\\', '\\\\')
kill = ("$ErrorActionPreference='SilentlyContinue';"
        "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                    f'--remote-debugging-port={CDP}', '--remote-allow-origins=*',
                    f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                    '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                    '--window-size=1400,1000',
                    f'http://127.0.0.1:{PORT}/gallery_v2/index.html?ship=ougen_8&_t={int(time.time()*1000)}'],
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


def ev(expr, t=120):
    mid[0] += 1
    ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                        'params': {'expression': expr, 'returnByValue': True, 'awaitPromise': True}}))
    end = time.time() + t
    while time.time() < end:
        m = json.loads(ws.recv())
        if m.get('id') == mid[0]:
            r = m.get('result', {})
            if r.get('exceptionDetails'):
                det = (r['exceptionDetails'] or {}).get('exception') or {}
                return '__EXC:' + str(det.get('description') or '')[:250]
            return r.get('result', {}).get('value')
    return None


for _ in range(70):
    time.sleep(0.8)
    if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
          "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 25) is True:
        break
time.sleep(3.5)

# 身份枚举：把数组摊平并逐个标出是否哨兵
ENUM = r"""((im)=>{
  try{
    const st=im._events||{};
    const res={};
    for(const k of Object.keys(st)){
      const v=st[k];
      const arr = Array.isArray(v)? v : [v];
      res[k]={
        n: arr.length,
        items: arr.map(f=>{
          try{
            if(f===window.__AUDIT_SENTINEL) return 'SENTINEL';
            if(f && f.fn && f.fn===window.__AUDIT_SENTINEL) return 'SENTINEL(wrapped)';
            return 'other:'+String((f&&(f.name||f.fn&&f.fn.name))||'anon');
          }catch(e){ return 'err'; }
        }),
      };
    }
    return res;            /* 直接返回对象，外层只 stringify 一次 */
  }catch(e){ return {err:String(e)}; }
})"""

print('=' * 96)
print('§323 实效验证（身份级：谁被摘掉、谁还在）')
print('=' * 96)

r0 = ev("""(()=>{
  try{
    const m=window.__l2ModelRef();
    if(!m||!m.internalModel) return '{"err":"NO_MODEL"}';
    const im=m.internalModel;
    window.__AUDIT_OLD=im;
    window.__AUDIT_SENTINEL=function auditSentinel(){};
    im.on('afterMotionUpdate', window.__AUDIT_SENTINEL);
    return JSON.stringify({events:(%s)(im)});
  }catch(e){ return 'ERR:'+e; }
})()""" % ENUM, 30)
print('\n【⓪ 挂哨兵 + 初始身份表】')
print(' ', r0)
d0 = {}
try:
    d0 = json.loads(r0) if isinstance(r0, str) else {}
except Exception:
    d0 = {}
a0 = (d0.get('events') or {}).get('afterMotionUpdate') or {}
print(f'  afterMotionUpdate n={a0.get("n")} items={a0.get("items")}')
if a0.get('n') != 2 or not any('SENTINEL' in str(x) for x in (a0.get('items') or [])):
    print('  ❌ 仪器不可用：挂哨兵后应为 n=2 且含 SENTINEL ⇒ 结论作废')
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sys.exit(3)

print('\n【① 切船（卡片点击 → 必然触发 my.off）】')
SWITCH = r"""(()=>{
  const want=%s;
  const cards=[...document.querySelectorAll('.card')];
  for(const c of cards){
    const py=(c.querySelector('.py')||{}).textContent||'';
    if(String(py).indexOf(want)==0){ c.click(); return 'CLICKED:'+want; }
  }
  return 'NO_CARD:'+cards.length;
})()"""
print('  ', ev(SWITCH % json.dumps('antu'), 30))
time.sleep(5.0)

print('\n【② 旧实例（切换后）身份表】')
r2 = ev("""(()=>{
  try{
    const im=window.__AUDIT_OLD;
    if(!im) return '{"err":"LOST_REF"}';
    return JSON.stringify({destroyed:!!im.destroyed, events:(%s)(im),
      count:im._eventsCount});
  }catch(e){ return 'ERR:'+e; }
})()""" % ENUM, 30)
print(' ', r2)
d2 = {}
try:
    d2 = json.loads(r2) if isinstance(r2, str) else {}
except Exception:
    d2 = {}
evb = d2.get('events') or {}
a2 = evb.get('afterMotionUpdate') or {'n': 0, 'items': []}
b2 = evb.get('beforeModelUpdate') or {'n': 0, 'items': []}

print('\n【③ 判读】')
print(f'  旧实例 destroyed = {d2.get("destroyed")}   _eventsCount={d2.get("count")}')
print(f'  beforeModelUpdate n={b2.get("n")} items={b2.get("items")}   ← 阳性对照')
print(f'  afterMotionUpdate  n={a2.get("n")} items={a2.get("items")}   ← 主判据')
print()
if d2.get('destroyed') is not True:
    print('  ⚠️ 旧实例未 destroyed ⇒ 切船无效 ⇒ 作废')
elif b2.get('n', 0) == 0:
    print('  ⚠️ 阳性对照为 0 ⇒ 有全局清理 ⇒ 无区分力 ⇒ 作废')
elif a2.get('n') == 1 and all('SENTINEL' in str(x) for x in (a2.get('items') or [])):
    print('  ✅ **§323 修复生效（身份级证据）**：')
    print('     · 切换前 afterMotionUpdate = [stateApply, SENTINEL]（2 个）')
    print('     · 切换后 = [SENTINEL]（1 个）⇒ 被摘掉的**正是 stateApply**')
    print('     · 同一实例上 beforeModelUpdate 仍残留 1 个 ⇒ 键没被整批清空')
    print('       （`_pinT` / `_frz` 无对应 off，泄漏照旧 —— 见下面 §B 全表）')
elif a2.get('n') == 2 and 'SENTINEL' in (a2.get('items') or []):
    print('  ❌ 泄漏仍在：stateApply 未被摘（数组仍 2 个，含哨兵）')
elif a2.get('n') == 0:
    print('  ⚠️ 整批清空（连哨兵也没了）⇒ 主判据不可采信，无法证明 off 精准')
    print('     但 beforeModelUpdate 残留说明不是整批清 ⇒ 更可能是 destroyed 时清 after*')
else:
    print(f'  ⚠️ 未覆盖的分支：n={a2.get("n")} items={a2.get("items")}')

ws.close()
subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
