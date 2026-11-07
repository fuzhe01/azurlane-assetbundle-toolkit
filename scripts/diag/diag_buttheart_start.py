#!/usr/bin/env python3
"""S685 查第 15 步「心形一开局就满」的根因：pin=12 从哪来。

## 决定性（wf16_s684 实测）
```
② 播放 touch_idle11 采样: [**12**, 0, 0.1, 0.4]
   +0.15s 已经是 v=12 且 **pin=12**
   ⇒ 判据「第一个采样点不该已经是终值」❌
③ 播完后 v=12 pin=12 constWins=34 ⇒ 这三条 ✅（revert=-1 ⇒ 该保持 12）
④ 阴性对照（touch_idle24 ⇒ 0）也都 ✅
⇒ **只有 ② 的第一采样点这一条红**
```

## 两种可能
```
A. 真回归：我的 S661 单链改动改变了写入时机（更早写 12）
   ⇒ 判据「不该一开局就满」是**真实的行为退化**
B. 探针时序：+0.15s 的第一个采样恰好落在曲线已经升满之后
   ⇒ 曲线是 0→12 的**快速上升**，0.15s 采样太晚
   ⇒ 这不是产品问题，是采样点太晚
```

## 判据
```
跑两次同一探针，看 first 是否恒为 12：
  恒 12 ⇒ 稳定现象（不管是不是回归，都要查清）
  偶发  ⇒ 时序问题
并且看 v10（上次全绿 commit）同一探针的 first 值 —— 这是最硬的对照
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
    """用独立探针密集采样 touch_idle11 起始段，看曲线真实上升速度。"""
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13200
    prof = os.path.join(ROOT, '.diag', 's685_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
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
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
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
                    return 'EXC:' + str(d.get('description') or '')[:120]
                return r.get('result', {}).get('value')
        return None

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S685 touch_idle11 起始段密集采样（每 25ms）+ ButtHeart1 写入者')
    print('=' * 92)

    # 在页面内做高密度采样（避免 CDP 往返延迟）
    INPAGE = """(()=>{try{
      window.__s685=[];
      const core=window.__l2CoreRef();
      const idx=core.getParameterIndex('ButtHeart1');
      if(idx<0) return 'no-param';
      const t0=performance.now();
      window.__l2play('touch_idle11');
      const tick=function(){
        const v=+core.getParameterValueByIndex(idx).toFixed(3);
        const dt=Math.round(performance.now()-t0);
        window.__s685.push([dt, v]);
        if(dt<2500) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      return 'started idx='+idx;
    }catch(e){return 'ERR:'+e.message;}})()"""
    print('  启动采样:', ev(INPAGE, 30))
    time.sleep(3.2)
    r = ev("(()=>{try{return JSON.stringify(window.__s685||[]);}catch(e){return 'ERR';}})()", 30)
    try:
        samples = json.loads(r)
    except Exception:
        samples = []
    print('  采样 %d 点（前 30）：' % len(samples))
    for dt, v in samples[:30]:
        print('    +%-5s ms  v=%s' % (dt, v))
    if samples:
        print('')
        print('  ⇒ 首个采样: +%sms v=%s' % (samples[0][0], samples[0][1]))
        # 找 v 首次 >= 11.9 的时刻
        hit = next((dt for dt, v in samples if v >= 11.9), None)
        print('  ⇒ v 首次达 12 的时刻: %s ms' % hit)
        print('  ⇒ v 首次非零的时刻: %s'
              % next((dt for dt, v in samples if v > 0.01), None))

    # pin 写入者
    print('')
    print('  pins（产品出口 __pinsOf 若存在）:')
    print('   ', ev("(()=>{try{"
           "if(typeof window.__pinsOf!=='function') return 'no-__pinsOf';"
           "var p=window.__pinsOf();"
           "return JSON.stringify(p&&p['ButtHeart1']!==undefined?p['ButtHeart1']:null);"
           "}catch(e){return 'ERR';}})()", 25))

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())