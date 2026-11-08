#!/usr/bin/env python3
"""S808 最小定位：为什么 target 自测的表达式返回 `{}`。

## 现象
```
probe 表达式返回 **`{}`**（空对象）
⇒ 说明 `return JSON.stringify(...)` 那行**根本没执行到**
⇒ 有更早的语句抛异常，而这个异常被最外层 `catch(e){return JSON.stringify({err:...})}`
   吞掉了，但连 err 都没出来 ⇒ 说明**连 catch 里也失败**，或表达式本身没被正确求值
⇒ 按 S799 判据：**"未观测到"必须给 why**，不能静默成 {}
```

## 本脚本逐层最小化
```
① typeof 四个关键出口（不调任何东西）
② 单独调 __l2ParamExecRef() 看返回
③ 单独调 __l2CoreRef() 看返回
④ 单独调 __l2ParamExecPut('Stock2',1) 看报错
⑤ 单独调 commit(...) 分别试 (core) / ()
⑥ 最后才组合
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

    port = 14100
    prof = os.path.join(ROOT, '.diag', 's808_%d' % os.getpid())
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

    def raw_ev(expr, t=60):
        """不过滤，返回原始 CDP result（看 exceptionDetails 与 type）"""
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m.get('result', {})
        return {'__timeout': True}

    def ev(expr, t=60):
        r = raw_ev(expr, t)
        if r.get('__timeout'):
            return 'TIMEOUT'
        if r.get('exceptionDetails'):
            d = (r['exceptionDetails'] or {}).get('exception') or {}
            return 'EXC:' + str(d.get('description') or '')[:300]
        return r.get('result', {}).get('value')

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(6.0)

    print('')
    print('=' * 92)
    print('S808 最小定位：为什么表达式返回 {}')
    print('=' * 92)

    steps = [
        ('① typeof 出口', "JSON.stringify({"
         "put:typeof window.__l2ParamExecPut,"
         "ref:typeof window.__l2ParamExecRef,"
         "core:typeof window.__l2CoreRef,"
         "tgt:typeof window.__l2TargetOf,"
         "st:typeof window.__l2SmoothStateOf})"),
        ('② __l2ParamExecRef()', "(function(){try{"
         "var p=window.__l2ParamExecRef();"
         "return JSON.stringify({type:typeof p, keys:p?Object.keys(p):null});"
         "}catch(e){return 'INNER_EXC:'+e.message}})()"),
        ('③ __l2CoreRef()', "(function(){try{"
         "var c=window.__l2CoreRef();"
         "return JSON.stringify({type:typeof c, hasIdx:typeof (c&&c.getParameterIndex)});"
         "}catch(e){return 'INNER_EXC:'+e.message}})()"),
        ('④ put alone', "(function(){try{"
         "window.__l2ParamExecPut('Stock2',1);"
         "return 'ok';"
         "}catch(e){return 'INNER_EXC:'+e.message}})()"),
        ('⑤ commit(core)', "(function(){try{"
         "var p=window.__l2ParamExecRef(), c=window.__l2CoreRef();"
         "p.commit(c); return 'ok(core)';"
         "}catch(e){"
         "  var m='INNER_EXC(core):'+e.message;"
         "  try{ p.commit(); m+=' | ok()'; }catch(e2){ m+=' | EXC():'+e2.message; }"
         "  return m;}})()"),
        ('⑥a 先设 cfg（S807 漏了这步！）', "(function(){try{"
         "window.__l2SmoothCfg={on:true, apply:false, params:{'Stock2':1}};"
         "window.__l2SmoothDurOverrideMs={'Stock2':1200};"
         "return JSON.stringify({cfg:window.__l2SmoothCfg,"
         " ov:window.__l2SmoothDurOverrideMs});"
         "}catch(e){return 'INNER_EXC:'+e.message}})()"),
        ('⑥ 完整一步（cfg 已设）', "(function(){try{"
         "var p=window.__l2ParamExecRef(), c=window.__l2CoreRef();"
         "window.__l2ParamExecPut('Stock2',1);"
         "p.commit(c);"
         "var t=window.__l2TargetOf('Stock2');"
         "var s=window.__l2SmoothStateOf('Stock2');"
         "var sh=window.__l2SmoothShadow?window.__l2SmoothShadow['Stock2']:null;"
         "return JSON.stringify({t:t, s:s, sh:sh});"
         "}catch(e){return 'INNER_EXC:'+e.message}})()"),
        ('⑦ 箭头函数版（对齐自测里的写法）',
         "(()=>{try{"
         "const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();"
         "return JSON.stringify({peType:typeof pe, "
         "commit:pe?typeof pe.commit:'NA'});"
         "}catch(e){return JSON.stringify({err:String(e&&e.message||e)});}})()"),
    ]
    for name, expr in steps:
        r = raw_ev(expr, 40)
        if r.get('__timeout'):
            print('\n%s ⇒ TIMEOUT' % name)
            continue
        exc = r.get('exceptionDetails')
        val = r.get('result', {}).get('value')
        print('\n%s' % name)
        if exc:
            d = (exc or {}).get('exception') or {}
            print('  ❌ CDP exceptionDetails: %s'
                  % str(d.get('description') or exc)[:280])
            print('  实际 type=%s value=%r'
                  % (r.get('result', {}).get('type'), val))
        else:
            print('  ✅ %s' % str(val)[:400])

    print('')
    print('=' * 92)
    print('⇒ 判据（S799：未观测必须给 why）')
    print('  · 若某步 INNER_EXC ⇒ 该调用本身抛错 ⇒ 定位到具体语句')
    print('  · 若 CDP exceptionDetails ⇒ 表达式语法/求值层面问题')
    print('  · 若全 ok 但①里某出口是 undefined ⇒ 出口未安装（S806 没生效）')
    print('=' * 92)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())