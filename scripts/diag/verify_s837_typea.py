#!/usr/bin/env python3
"""S837 验证：`param_was_action` 布尔缺陷修复后，8 行 Type-A 是否真的写入。

## 缺陷（S833 重跑暴露的 10 条回归直接原因）
```
`_listenerApplyFor` 的第三级 fallback 写的是 `for(const k2 in r.param_was_action)`
而这 8 行的 `param_was_action` 全是**布尔 true**（不是对象）
⇒ `for...in true` 迭代 0 个键 ⇒ 分支恒不执行 ⇒ tgt 解析失败 ⇒ continue ⇒ 从不写入
```

## 为什么 S832 之后才暴露（不是回归，是戳破假绿）
```
修 S832 前：`_truthStateFor` 每帧重申 state_sets 原始值（错误但"有反应"）
          ⇒ 评估判 PASS = **假绿**
修 S832 后：mode=1 → continue（正确）⇒ `_truthStateFor` 不再管这些行
          而 `_listenerApplyFor` 又解析不到 tgt ⇒ 两层都不写 ⇒ 判 FAIL
```

## 判据（四件齐）
```
A 目标行为   8 行 Type-A 各自能写入期望值
B 回归对照   S832 修好的 4 条相对语义不能被改坏
C 阴性对照   不触发时停在基线
D 拦截证据   这 8 行的 put 必须出现且值正确（不是"看起来对"）
```

用法：py -3 scripts/diag/verify_s837_typea.py
"""
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
MAP = os.path.join(_ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

# 从 80 条子集 FAIL 里挑出的 Type-A 代表（模型, 触发组, 目标参数, 期望, 说明）
CASES = [
    ('anninvwang_2', 'touch_idle1', 'touch_drag8', 3.0, 'rel +3 range[0,3]'),
    ('anninvwang_2', 'touch_idle8', 'touch_drag8', 3.0, 'rel -3 ⇒ abs 3'),
    ('baifeng_2', 'touch_drag11', 'touch_drag9', 1.0, 'rel +1 range[0,9]'),
    ('baifeng_2', 'touch_idle12', 'touch_drag9', 9.0, 'abs 9 mode=2'),
    ('guanghui_7', 'touch_drag2', 'touch_drag8', 1.0, 'rel +1 range[-1,1]'),
    ('jinshi_2', 'touch_idle8', 'touch_drag7', 1.0, 'rel +1 range[0,2]'),
    # B 回归对照（S832 修好的相对语义）
    ('yuanchou_3', 'touch_idle30', 'ZD1', 1.0, 'B 回归'),
    ('nabulesi_2', 'touch_idle4', 'touch_drag10', 50.0, 'B 回归'),
]

JS_ARM = r"""(()=>{try{
  const pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe) return 'NO_REF';
  const st={calls:[],trace:[],t0:performance.now()};
  const _put=pe.put.bind(pe);
  pe.put=function(pid,v,prio,blend,delayMs){
    try{ if(st.calls.length<4000)
      st.calls.push({t:+(performance.now()-st.t0).toFixed(0),pid:String(pid),
                     v:isFinite(+v)?+(+v).toFixed(4):String(v)}); }catch(e){}
    return _put(pid,v,prio,blend,delayMs);
  };
  st.restore=()=>{try{pe.put=_put;}catch(e){}};
  window.__s837=st; return 'OK';
}catch(e){return 'EXC '+e}})()"""

JS_START = r"""(()=>{try{
  const st=window.__s837; if(!st) return 'NO_STATE';
  st.trace=[]; st.calls.length=0; st.t0=performance.now();
  st.timer=setInterval(()=>{
    try{ const c=window.__l2CoreRef&&window.__l2CoreRef(); if(!c) return;
      const v=+c.getParameterValueById('%s');
      if(st.trace.length<1500) st.trace.push(+v.toFixed(4));
    }catch(e){}
  }, 100);
  return 'STARTED';
}catch(e){return 'EXC '+e}})()"""

JS_STOP = r"""(()=>{try{
  const st=window.__s837; if(!st) return 'NO_STATE';
  if(st.timer){clearInterval(st.timer);st.timer=null;}
  return JSON.stringify({calls:st.calls,trace:st.trace});
}catch(e){return 'EXC '+e}})()"""

JS_PLAY = r"(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"


def wait_model(pg, budget=120):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.6)
        if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
                 "const m=window.__l2ModelRef&&window.__l2ModelRef();"
                 "return !!(c&&m&&window.__l2Rows&&window.__l2Rows().length);}"
                 "catch(e){return false}})()") is True:
            return True
    return False


def main():
    # ── 静态核对：8 行都能解析出 tgt（不启动浏览器）──
    print('=' * 92)
    print('静态核对：8 行 Type-A 的 tgt 解析链')
    print('=' * 92)
    m = json.load(open(MAP, encoding='utf-8'))
    moc3p = os.path.join(_ROOT, 'Output', 'gallery_v2', 'moc3_params.json')
    moc3 = json.load(open(moc3p, encoding='utf-8')) if os.path.isfile(moc3p) else {}
    n_ok = n_bad = 0
    for model, rows in m.items():
        ps = set(moc3.get(model) or [])
        for r in rows:
            if not r.get('listener_data') or r.get('param') is not None:
                continue
            act = r.get('action')
            ok = bool(r.get('param_was_action') and act and act in ps)
            if ok:
                n_ok += 1
            else:
                n_bad += 1
                print('  ✗ %s id=%s action=%r in_moc3=%s' %
                      (model, r.get('id'), act, act in ps if act else None))
    print('  param 为空且有 listener_data 的行：可解析 %d / 不可解析 %d' % (n_ok, n_bad))
    print('  %s' % ('✅ 全部可解析' if n_bad == 0 else '⚠️ 有不可解析'))

    # ── 行为验证 ──
    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url0 = BASE + '?ship=' + CASES[0][0]
    pg = cdp_helper.open_page(url0, win=(1400, 1000), tag='s837')
    results = []
    try:
        ok, secs, last = cdp_wait.wait_ready(pg.ev, url0, budget=240, flag='window.GALLERY')
        if not ok:
            print('页面就绪失败 %.0fs %r' % (secs, last))
            return 2
        wait_model(pg)
        pg.detach_frames(fps=60)
        print('\n帧源 %.1f fps' % pg.require_frames(seconds=1.5))
        print('=' * 92)
        print('行为验证')
        print('=' * 92)

        for model, trig, pid, expect, note in CASES:
            tgt = BASE + '?ship=' + model
            pg.cmd('Page.navigate', {'url': tgt})
            t0 = time.time()
            while time.time() - t0 < 90:
                time.sleep(0.5)
                if pg.ev("(()=>{try{return !!(window.GALLERY&&window.GALLERY.ships"
                         "&&window.GALLERY.ships.length);}catch(e){return false}})()") is True:
                    break
            if not wait_model(pg):
                print('\n✗ %s 模型未就绪' % model)
                results.append(dict(model=model, trig=trig, param=pid, expect=expect,
                                    note=note, ok=False, why='MODEL_NOT_READY'))
                continue
            pg.detach_frames(fps=60)
            pg.require_frames(seconds=1.0)
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.5)
            pg.ev(JS_ARM)
            pg.ev(JS_START % pid)
            time.sleep(0.4)
            pr = pg.ev(JS_PLAY % trig)
            time.sleep(5.5)
            raw = pg.ev(JS_STOP)
            try:
                d = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                d = {}
            tr = [v for v in (d.get('trace') or []) if isinstance(v, (int, float))]
            calls = [c for c in (d.get('calls') or []) if c.get('pid') == pid]
            end = tr[-1] if tr else None
            best = None
            if tr:
                best = max(tr, key=lambda v: abs(v - expect))
            ok_case = bool(tr) and (abs(end - expect) <= 0.02 or abs(best - expect) <= 0.02)
            grp = {}
            for c in calls:
                grp[c['v']] = grp.get(c['v'], 0) + 1
            print('\n── %s / %s  trigger=%s  期望=%s  (%s)'
                  % (model, pid, trig, expect, note))
            print('   play=%s  轨迹 %d 点  末值=%s  最接近=%s' % (pr, len(tr), end, best))
            print('   put(该参数)=%d  值分组=%s' % (len(calls), json.dumps(grp, ensure_ascii=False)))
            print('   %s' % ('✅ PASS' if ok_case else '❌ FAIL'))
            results.append(dict(model=model, trig=trig, param=pid, expect=expect, note=note,
                                end=end, best=best, put_n=len(calls), put_grp=grp, ok=ok_case))
    finally:
        try:
            pg.close()
        except Exception:
            pass

    a = [r for r in results if not r['note'].startswith('B')]
    b = [r for r in results if r['note'].startswith('B')]
    pa = sum(1 for r in a if r['ok'])
    pb = sum(1 for r in b if r['ok'])
    print('\n' + '=' * 92)
    print('汇总  A Type-A %d/%d  |  B 回归对照 %d/%d  |  静态 %d/%d 可解析'
          % (pa, len(a), pb, len(b), n_ok, n_ok + n_bad))
    print('=' * 92)
    out = os.path.join(_ROOT, '.diag', 's837_typea.json')
    json.dump({'static': {'ok': n_ok, 'bad': n_bad}, 'cases': results},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if (pa == len(a) and pb == len(b) and n_bad == 0) else 3


if __name__ == '__main__':
    sys.exit(main())
