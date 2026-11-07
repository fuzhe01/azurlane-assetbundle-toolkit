#!/usr/bin/env python3
"""诊断用户报的 ougen_8 第 2 个问题：
「touch_idle11/12 播完角色身上出现心形/唇印，而这两个动作不该把参数固定住 ——
  动作只会播『心形存在的动画』，不管播放前在不在。」

## 判据（要分辨的三种可能）
```
A) 我的实现把 `ButtHeart1` 钉成 12 且**每帧重申** ⇒ 压过 motion 曲线
   ⇒ 现象：动作一开始心形就是满的（曲线 0→4→8→12 的渐显被吃掉）
B) 动作播完后 pins 仍留着 12 ⇒ 心形**永远存在**（离开动作也不消失）
C) 真源确实如此（动作本身就只有「有心形」的版本）⇒ 不是缺陷
```

## 采样点（必须在**播放中**与**播放后**都采）
```
① 播之前          —— 基线（心形应不存在）
② 播 touch_idle11 后 0.2s  —— 早期（曲线应还在 0→12 爬升中）
③ 播 +1.5s        —— 中期（曲线应到 12）
④ 播完（12.5s）+0.5s —— 应是「动作结束后」的真源行为
```
**⚠️ 关键：`getParameterValueByIndex` 在帧末会被 `loadParameters()` 恢复快照，
   外部读到的**不等于**产生当前像素的值 ⇒ 必须同时用 `getDrawableOpacity` 交叉验证。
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'heartprobe')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('probe_heart_pin'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--trigger', default='touch_idle11')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--port', type=int, default=10380)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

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
                ws = websocket.create_connection(tt[0], timeout=180, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=90):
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

    param = a.param
    # 找该参数驱动的 drawable（用于像素交叉验证）
    drv = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        if(pi<0) return JSON.stringify({exists:false});
        const lo=c.getParameterMinimumValue(pi), hi=c.getParameterMaximumValue(pi);
        const n=c.getDrawableCount();
        const snap=(v)=>{ c.setParameterValueByIndex(pi,v); c.update();
          const o=[]; for(let i=0;i<n;i++) o.push(+c.getDrawableOpacity(i)); return o; };
        const A=snap(lo), B=snap(hi);
        const ch=[]; for(let i=0;i<n;i++) if(Math.abs(A[i]-B[i])>0.01) ch.push(i);
        c.setParameterValueByIndex(pi,c.getParameterDefaultValue(pi)); c.update();
        return JSON.stringify({exists:true, lo:+lo, hi:+hi, driven:ch});
      }catch(e){ return JSON.stringify({err:String(e)}); }
    })()""" % json.dumps(param), 60)
    info = json.loads(drv) if isinstance(drv, str) else {}
    print('=' * 92)
    print(f'{a.model} / {a.trigger} / 参数 {param}')
    print('=' * 92)
    print(f'  参数存在={info.get("exists")}  range=[{info.get("lo")},{info.get("hi")}]'
          f'  驱动 {len(info.get("driven") or [])} 个 drawable')
    driven = info.get('driven') or []

    JS_SNAP = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const pi=c.getParameterIndex(%s);
        const v=(pi>=0)? +c.getParameterValueByIndex(pi).toFixed(4) : null;
        const o=[]; for(const i of %s){ try{ o.push(+c.getDrawableOpacity(i).toFixed(3)); }catch(e){} }
        /* pins 里是否被钉住 */
        const as=(window.__actionStatePinsByModel||{})[%s] || {};
        const pin=(as[%s]!==undefined)? as[%s] : null;
        const cur=(window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||'';
        return JSON.stringify({v:v, maxO: o.length? Math.max(...o):null,
          pin:pin, cur:String(cur)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % (json.dumps(param), json.dumps(driven),
               json.dumps(str(a.model)), json.dumps(param), json.dumps(param))

    def snap(tag):
        r = ev(JS_SNAP, 30)
        print(f'  {tag:<28} {r}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print('\n【① 播之前（基线）】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    s0 = snap('baseline(idle)')

    print(f'\n【② 播 {a.trigger} 后按时间采样】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.trigger), 25)
    for tag, wait in (('+0.2s', 0.2), ('+0.6s', 0.4), ('+1.6s', 1.0), ('+3.0s', 1.4),
                      ('+6.0s', 3.0), ('+9.0s', 3.0)):
        time.sleep(wait)
        snap(f'{a.trigger} {tag}')

    print(f'\n【③ 等动作播完（12.5s）再看】')
    time.sleep(5.0)
    snap('after-finish')
    time.sleep(2.5)
    snap('after-finish+2.5s')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print(f'''  · 基线 pin 应为 null 或 0，maxO 应 ≈ 0（心形不存在）
  · 若 +0.2s 时 **pin 已经是 {info.get("hi")} 且 maxO 已满** ⇒ 情况 A：
      我的 pins 每帧重申，把曲线 0→{info.get("hi")} 的渐显吃掉了
  · 若 after-finish 时 **pin 仍是 {info.get("hi")} 且 maxO 仍满** ⇒ 情况 B：
      动作结束后钉住不释放 ⇒ 心形"永远存在"
  · 若曲线本身从 0 平滑爬升且 pin 为 null ⇒ 情况 C：真源本来如此，不是缺陷''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
