#!/usr/bin/env python3
"""S819 最终定位 40303725 目标参数（在正确状态下测可见性）。

## 已收敛到 2 个候选（ButtHeart2 / BoobHeart）
```
① 值域：两者都是 [0,1] ✅
② touch_idle11 曲线：两者都是 stepped，t=10.5 时 0→1，末值 1 ✅
③ curve_nature：两者都只在 touch_idle11 是 anim ✅
⇒ **数据侧完全等价，无法通过数据区分**

## 新判据：在 touch_idle11 播放到 t>10.5 时测「谁驱动可见图元」
```
S818 在 idle 状态下测：两者都改变 0 件
  ⇒ 因为曲线把它们压在 0，且**可能它们只在特定组才可见**

⇒ 正确做法：**播 touch_idle11 到 t≈11s（曲线已把值推到 1）**
   此时读所有 drawable opacity ⇒ 与"强制两值归 0"的基线对比
   ⇒ 谁驱动了图元可见性 ⇒ 即目标参数
```

## 阴性对照
```
· 同一时刻把候选参数**强制写 0** ⇒ 若该参数驱动图元，opacity 应回落到基线
· 若写入 0 无任何变化 ⇒ 该参数不驱动当前可见图元 ⇒ 不是目标
```
"""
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
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'ougen_8'


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14220
    prof = os.path.join(ROOT, '.diag', 's819_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=180):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(7.0)

    print('')
    print('=' * 96)
    print('S819 在 touch_idle11 播放到 t>10.5 时测候选的可见性')
    print('=' * 96)

    R = """(()=>{return new Promise(function(res){
      const t=ms=>new Promise(r=>setTimeout(r,ms));
      (async()=>{
      try{
        const c=window.__l2CoreRef&&window.__l2CoreRef();
        const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
        const mm=im&&im.motionManager;
        if(!c||!mm) return res(JSON.stringify({err:'missing'}));
        const CANDS=['ButtHeart2','BoobHeart','ButtHeart1','HeartEyes'];
        const ix={}; for(const n of CANDS){ ix[n]=c.getParameterIndex(n); }
        const rd=function(){ const o={}; for(const n of CANDS){
          const i=ix[n]; o[n]=(i>=0)? +c.getParameterValueByIndex(i).toFixed(4):null; } return o; };
        const snapOp=function(){
          const n=c.getDrawableCount?c.getDrawableCount():0;
          const a=new Array(n);
          for(let i=0;i<n;i++){ a[i]=+c.getDrawableOpacity(i).toFixed(3); }
          return a;
        };
        const diff=function(a,b){
          let n=0, mx=0, idx=[];
          for(let i=0;i<a.length;i++){
            const d=Math.abs(a[i]-b[i]);
            if(d>0.01){ n++; if(d>mx) mx=d; if(idx.length<8) idx.push(i); }
          }
          return {n:n, mx:+mx.toFixed(3), idx:idx};
        };
        const out={probes:{}, trace:[]};
        /* ① 播 touch_idle11，等到 t≈11.5s（曲线已把 ButtHeart2/BoobHeart 推到 1） */
        try{ mm.startMotion('touch_idle11',0,3); }catch(e){}
        const t0=performance.now();
        while(performance.now()-t0 < 11800){
          out.trace.push({ms:Math.round(performance.now()-t0), v:rd()});
          await t(400);
        }
        out.paramsAtPeak = rd();
        const opAtPeak = snapOp();
        out.opAtPeakN = opAtPeak.length;

        /* ② 逐个候选：强制写 0，看 opacity 是否变化（有变化 ⇒ 该参数驱动可见图元） */
        for(const n of CANDS){
          const i=ix[n];
          if(i<0){ out.probes[n]={err:'NOT_FOUND'}; continue; }
          const old=c.getParameterValueByIndex(i);
          c.setParameterValueByIndex(i, 0); c.update();
          const op0=snapOp();
          c.setParameterValueByIndex(i, old); c.update();
          out.probes[n]={old:+old.toFixed(4), diffWhenZero:diff(opAtPeak, op0)};
          await t(120);
        }
        res(JSON.stringify(out));
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
      })();
    });})()"""
    raw = ev(R, 170)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])

    tr = d.get('trace') or []
    print('\n[① 播 touch_idle11 到 t≈11.8s 的参数值]')
    print('  采样 %d 点' % len(tr))
    if tr:
        print('  轨迹(每 2 点抽 1，末 12): %s'
              % [x.get('v') for x in tr[-12:]])
    print('  峰值时刻参数: %s' % json.dumps(d.get('paramsAtPeak'), ensure_ascii=False))
    print('  drawable 总数: %s' % d.get('opAtPeakN'))

    print('\n[② 逐个强制写 0，看 opacity 变化（有变化 ⇒ 驱动可见图元）]')
    probes = d.get('probes') or {}
    print('  %-16s %-8s %-9s %-9s %s' % ('参数', '峰值', '改变件数', '最大Δ', '改变的 drawable'))
    ranked = []
    for n in ('ButtHeart2', 'BoobHeart', 'ButtHeart1', 'HeartEyes'):
        p = probes.get(n) or {}
        if p.get('err'):
            print('  %-16s %s' % (n, p['err'])); continue
        dd = p.get('diffWhenZero') or {}
        ranked.append((n, dd.get('n') or 0, dd.get('mx') or 0))
        print('  %-16s %-8s %-9s %-9s %s'
              % (n, p.get('old'), dd.get('n'), dd.get('mx'), str(dd.get('idx'))[:36]))

    print('')
    print('=' * 96)
    vis = [r for r in ranked if r[1] > 0]
    if vis:
        print('⇒ 峰值时刻**驱动可见图元**的候选: %s' % [(n, c) for n, c, _ in vis])
        print('   ⇒ 其中值域 [0,1] 且 change 写 1/0 的: **ButtHeart2 / BoobHeart**')
        if len([n for n, _, _ in vis if n in ('ButtHeart2', 'BoobHeart')]) == 1:
            print('   ⇒ **唯一定位成功**')
        else:
            print('   ⇒ 两者都在驱动（可能互为"心脏+胸部"两处效果）')
    else:
        print('⇒ 峰值时刻这些参数都不驱动可见图元')
        print('   ⇒ 说明它们在当前组不可见 ⇒ 该行可能本就不产生可见效果')
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())