#!/usr/bin/env python3
"""S804 验证 S803 的 dt 钳制生效（大 delta 被钳到 1000ms）。

## 判据（S802 的对照组）
```
S802（无钳制）：喂 5×600000ms ⇒ elapsedTime 前进 **605862 ms**
S804（有钳制 1000ms）：同样操作 ⇒ elapsedTime 前进应 ≈ **5 × 1000 = 5000 ms**
  ⇒ 若前进 ≈5000 ⇒ **钳制生效** ✅
  ⇒ 若前进仍 ≈600000 ⇒ 钳制未生效（需查包装是否被调用）
⇒ 这个对照有区分力：两个数量级差异（600000 vs 5000）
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

    port = 14040
    prof = os.path.join(ROOT, '.diag', 's804_%d' % os.getpid())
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

    def ev(expr, t=150):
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
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S804 验证 dt 钳制生效（对照 S802：605862ms → 应 ≈5000ms）')
    print('=' * 96)

    print('\n[① 钳制是否安装]')
    print('  __l2DtCap: %s' % str(ev(
        "(()=>{try{const c=window.__l2DtCap;"
        "return JSON.stringify(c?{installed:c.installed,cap_ms:c.cap_ms,hits:c.hits()}:null);}"
        "catch(e){return 'ERR';}})()", 25))[:250])

    print('\n[② 喂 5×600000ms，看 elapsedTime 前进多少]')
    R = """(()=>{return new Promise(function(res){
      try{
        const m=window.__l2ModelRef&&window.__l2ModelRef();
        const im=m&&m.internalModel;
        const TS=PIXI.Ticker&&PIXI.Ticker.shared;
        const core=window.__l2CoreRef&&window.__l2CoreRef();
        const mm=im&&im.motionManager;
        if(!m||!im||!core||!mm||!TS){ res(JSON.stringify({err:'missing'})); return; }
        const names=['ParamAngleX','ParamBreath','ButtHeart1'];
        const rd=function(){const o={};for(const n of names){
          try{const i=core.getParameterIndex(n);if(i>=0)o[n]=+core.getParameterValueByIndex(i).toFixed(4);}catch(e){}}return o;};
        const out={elBefore:null, elAfter:null, advanced:null, hitsBefore:null,
                   hitsAfter:null, before:null, after:null, steps:[]};
        out.elBefore=(typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null;
        try{ out.hitsBefore=window.__l2DtCap?window.__l2DtCap.hits():null; }catch(e){}
        try{ mm.startMotion('touch_idle11',0,3); }catch(e){}
        let n=0;
        const warm=function(){
          n++;
          if(n<6){ requestAnimationFrame(warm); return; }
          out.before=rd();
          for(let k=0;k<5;k++){
            try{ TS.update(performance.now()+600000+k*1000); }
            catch(e){ out.steps.push({k:k,err:String(e&&e.message||e)}); continue; }
            const cur=rd();
            let nan=[]; for(const nm in cur){ const v=cur[nm];
              if(typeof v!=='number'||!isFinite(v)) nan.push(nm+'='+v); }
            out.steps.push({k:k, nan:nan,
                            el:(typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null});
          }
          out.elAfter=(typeof m.elapsedTime==='number')?+m.elapsedTime.toFixed(2):null;
          out.advanced=(typeof out.elAfter==='number'&&typeof out.elBefore==='number')
                       ?+(out.elAfter-out.elBefore).toFixed(2):null;
          try{ out.hitsAfter=window.__l2DtCap?window.__l2DtCap.hits():null; }catch(e){}
          out.after=rd();
          res(JSON.stringify(out));
        };
        requestAnimationFrame(warm);
      }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
    });})()"""
    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('  解析失败:', str(raw)[:400]); d = {}
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    print('  elapsedTime: %s → %s（前进 **%s** ms）'
          % (d.get('elBefore'), d.get('elAfter'), d.get('advanced')))
    print('  钳制命中次数: %s → %s' % (d.get('hitsBefore'), d.get('hitsAfter')))
    print('  喂前: %s' % json.dumps(d.get('before'), ensure_ascii=False))
    for s in (d.get('steps') or []):
        print('    #%s el=%-10s %s' % (s.get('k'), s.get('el'),
                                       ('❌ NaN:' + str(s['nan'])) if s.get('nan') else ''))
    print('  喂后: %s' % json.dumps(d.get('after'), ensure_ascii=False))

    print('')
    print('=' * 96)
    adv = d.get('advanced')
    hb, ha = d.get('hitsBefore'), d.get('hitsAfter')
    if d.get('err'):
        print('⇒ 探针失败')
    elif not isinstance(adv, (int, float)):
        print('⇒ 读不到 elapsedTime 前进量，需重跑')
    elif adv > 100000:
        print('⇒ ❌ **前进 %.0f ms > 100000 ⇒ 钳制未生效**（对照 S802 的 605862）' % adv)
        print('   ⇒ 需查包装是否被调用（vendor 可能缓存了原函数引用）')
    elif adv <= 20000:
        print('⇒ ✅ **钳制生效**：前进 %.0f ms（S802 无钳制时是 605862 ms）' % adv)
        print('   钳制命中 %s 次（5 次喂大 delta ⇒ 应有 5 次命中）'
              % ((ha - hb) if (isinstance(ha, (int, float)) and isinstance(hb, (int, float))) else '?'))
        print('   ⇒ 后台切回最多推进 1 秒/次，不再跳 600 秒 ✅')
    else:
        print('⇒ ⚠️ 前进 %.0f ms：介于两者之间，需人工判读' % adv)
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())