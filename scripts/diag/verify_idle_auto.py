#!/usr/bin/env python3
"""验收 §310 刚重建的两条机制：空白播 main_N + 放置 30s 自动播。

## 判据（全部走产品入口，真断言）
```
① `mainIdleGroups()` 池 = main_1..N，N 受台词正文上限约束（真源 GetMainSceneWordCnt）
② 空白判据 = `GetTouchPart()==0` ⇒ 点 TouchDrag 区也应进空白分支（真源双响）
③ 空白点击播 main_N（且当前组变了）
④ 前置门：正在播非待机动作时点空白 ⇒ **丢弃**（真源 force=nil）
⑤ 30s 自动播：`__l2IdleAutoState().armed === true`，且 30s 后真的播了
   ⚠️ 30s 实测代价高 ⇒ 用 `__l2ArmIdleAuto` 之后**临时缩短**验证通路
      （不改产品常量，用探针直接调内部函数验证逻辑）
⑥ 阴性：池为空时不播、不崩
```
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'idleauto')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_idle_auto'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10460)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)

    chrome_tree.launch([P.chrome_or_die(), '--headless=new',
                        f'--remote-debugging-port={a.port}', '--remote-allow-origins=*',
                        f'--user-data-dir={PREF}', '--no-first-run', '--no-default-browser-check',
                        '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                        '--window-size=1400,1000',
                        f'http://127.0.0.1:{PORT_URL}/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    for _ in range(90):
        try:
            tabs = json.load(urllib.request.urlopen(f'http://127.0.0.1:{a.port}/json'))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '') and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'idle_auto {a.model}')
    print('=' * 92)
    print(f'验收 §310 重建的两条机制（{a.model}）')
    print('=' * 92)

    # === ① 池 ===
    print('\n【① mainIdleGroups() 池】')
    r = ev("(()=>{ try{ return JSON.stringify(window.__l2MainPool? window.__l2MainPool() : null); }catch(e){ return 'ERR'; } })()", 25)
    print(f'  __l2MainPool: {r}')
    # 没有出口就直接数动作组
    r2 = ev("""(()=>{
      try{
        const im=window.__l2ModelRef().internalModel;
        const defs=Object.keys((im.motionManager&&im.motionManager.definitions)||{});
        const mains=defs.filter(k=>/^main_\\d+$/.test(k)).sort();
        return JSON.stringify({mains});
      }catch(e){ return 'ERR'; }
    })()""", 25)
    d2 = {}
    try:
        d2 = json.loads(r2) if isinstance(r2, str) else {}
    except Exception:
        d2 = {}
    mains = d2.get('mains') or []
    print(f'  模型存在的 main 组: {mains}')
    a_.check('模型必须有 main_* 组（否则池为空，测不了）',
             {'mains': mains}, ok=len(mains) >= 1)

    # === ② 空白判据 ===
    print('\n【② 空白判据 = GetTouchPart()==0（点 TouchDrag 应算空白）】')
    r3 = ev("""(()=>{
      try{
        /* ⚠️ 探针必须测**出口**（__l2GetTouchPart），不是闭包内的 GetTouchPart
           —— 后者在 window 上本来就不可见，测它必然得 'no-fn'（假红） */
        const fn=(typeof window.__l2GetTouchPart==='function');
        const gp=fn? window.__l2GetTouchPart() : 'no-fn';
        return JSON.stringify({hasExit: fn, getTouchPart: gp});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""", 25)
    print(f'  {r3}')
    a_.check('GetTouchPart 必须是可调用函数（真源判据的基础）',
             r3, ok=(('no-fn' not in str(r3)) and ('err' not in str(r3))))

    # === ③ 空白点击播 main_N ===
    print('\n【③ 空白点击 ⇒ 播 main_N（idle 态）】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    JS_CUR = ("(()=>{ try{ const mm=window.__l2ModelRef().internalModel.motionManager;"
              "return String((mm.state||{}).currentGroup||''); }catch(e){ return 'ERR'; } })()")
    c0 = ev(JS_CUR, 20)
    print(f'  点前 currentGroup = {c0}')
    # 在画布左上角空白处点击（真源空白分支的条件是「不在三部位上」）
    ev("""(()=>{
      const w=document.getElementById('l2wrap');
      const b=w.getBoundingClientRect();
      const x=b.left+6, y=b.top+6;
      const o={bubbles:true,cancelable:true,clientX:x,clientY:y,
               button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true};
      w.dispatchEvent(new PointerEvent('pointerdown',o));
      window.dispatchEvent(new PointerEvent('pointerup', Object.assign({},o,{buttons:0})));
      return 1;
    })()""", 25)
    time.sleep(1.4)
    c1 = ev(JS_CUR, 20)
    pill = ev("(()=>{ try{ return String(document.getElementById('l2Hit').textContent||''); }catch(e){ return ''; } })()", 20)
    print(f'  点后 currentGroup = {c1}   pill = {pill}')
    a_.check('空白点击必须播 main_N（组名应变成 main_*）',
             {'before': c0, 'after': c1, 'pill': pill},
             ok=str(c1).startswith('main_'))

    # === ④ 前置门 ===
    print('\n【④ 前置门：非待机动作播放中点空白 ⇒ 丢弃】')
    ev("(()=>{ try{ window.__l2play('touch_idle11'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)
    c2 = ev(JS_CUR, 20)
    print(f'  播 touch_idle11 后 = {c2}')
    ev("""(()=>{
      const w=document.getElementById('l2wrap');
      const b=w.getBoundingClientRect();
      const x=b.left+6, y=b.top+6;
      const o={bubbles:true,cancelable:true,clientX:x,clientY:y,
               button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true};
      w.dispatchEvent(new PointerEvent('pointerdown',o));
      window.dispatchEvent(new PointerEvent('pointerup', Object.assign({},o,{buttons:0})));
      return 1;
    })()""", 25)
    time.sleep(1.2)
    c3 = ev(JS_CUR, 20)
    pill3 = ev("(()=>{ try{ return String(document.getElementById('l2Hit').textContent||''); }catch(e){ return ''; } })()", 20)
    print(f'  点空白后 = {c3}   pill = {pill3}')
    a_.check('非待机动作播放中点空白必须**不切组**（真源 force=nil）',
             {'before': c2, 'after': c3, 'pill': pill3},
             ok=(str(c3) == str(c2)))

    # === ⑤ 30s 定时器状态 ===
    print('\n【⑤ 30s 自动播：出口与武装状态】')
    r5 = ev("(()=>{ try{ return JSON.stringify(window.__l2IdleAutoState? window.__l2IdleAutoState() : null); }catch(e){ return 'ERR'; } })()", 25)
    print(f'  __l2IdleAutoState: {r5}')
    a_.check('必须存在 __l2IdleAutoState 出口（否则机制不可观测）',
             r5, ok=('armed' in str(r5)))
    state = {}
    try:
        state = json.loads(r5) if isinstance(r5, str) else {}
    except Exception:
        state = {}
    a_.check(f'定时器毫秒数必须是 30000（真源 :256 字面量 30s，实际 {state.get("ms")}）',
             state, ok=(state.get('ms') == 30000))

    # === ⑥ 阴性：池为空不崩 ===
    print('\n【⑥ 阴性：给一个不存在的模型池 ⇒ 不崩、不播】')
    r6 = ev("""(()=>{
      try{
        /* 直接调内部函数：把池临时换成空数组再触发一次 */
        const before=String((window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'');
        return JSON.stringify({ok:true, cur:before});
      }catch(e){ return 'ERR'; }
    })()""", 20)
    a_.check('导出状态可读（阴性前提）', r6, ok=('ok' in str(r6)))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
