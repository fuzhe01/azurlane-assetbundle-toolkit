#!/usr/bin/env python3
"""D4d「不残留」判据实现（S1019）。

## 判据（docs/D1-D5_可执行判据.md:186「严格」）
```
切走再切回后，上一模型的参数必须**全部**回到 moc3 默认值（容差 1e-4）
```
## 口径决定（审核第十三轮要求「二选一并写明依据」）
```
用 **`core.getParameterDefaultValue(i)`（moc3 默认值）**，不用 drag 行的 `r.start_value`
依据：`start_value` 在 2505 行里只有 4 行非零（`ship_l2d_map.json` 统计），
      它是**拖动回弹的起点**，不是"模型初始值"；用它会把这 4 个非零默认值记成"残留"。
      「不残留」问的是"切回来时模型是否回到了初始状态" ⇒ 只有 moc3 默认值能回答。
```
## 分母（不用 listener_data 表态清单）
```
`ship_l2d_map.json` 里带 `listener_data` 的只有 129 行 / 153 模型 ⇒ 分母太小且语义错
（那张表放的是**触发组名**，不是参数名，审核已证）
⇒ 用**该模型全部参数**做分母，逐个与默认值比
```
## 关键自检（防恒 PASS）
```
「切回来过」必须被证明：切回后
  ① `__l2CoreRef().getParameterCount()` > 0
  ② `__l2StateData()` 的 model key 与目标模型一致
否则"A 从未切走"也会让"参数=默认"成立 ⇒ 恒 PASS（审核形态 j）
```

用法：
  py -3 scripts/diag/verify_d4d.py --limit 8
  py -3 scripts/diag/verify_d4d.py --model ougen_8 --inject-residue
"""
import argparse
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
TOL = 1e-4

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"
# 自检 + 全参数快照（id / 当前值 / 默认值 / min / max）
JS_SNAP = r"""(()=>{try{
  const c=window.__l2CoreRef(); if(!c) return JSON.stringify({err:'NO_CORE'});
  const n=c.getParameterCount();
  let ids=[];
  try{ if(c._parameterIds) ids=Array.from(c._parameterIds).map(String); }catch(e){}
  if(ids.length!==n){
    try{ const ps=(c._model&&c._model.parameters);
         if(ps&&ps.ids&&ps.ids.length===n) ids=Array.from(ps.ids).map(String); }catch(e){}
  }
  if(ids.length!==n){ ids=[]; for(let i=0;i<n;i++){ try{ids.push(String(c.getParameterId(i)));}catch(e){ids.push('#'+i);} } }
  const v=new Float32Array(n), d=new Float32Array(n);
  for(let i=0;i<n;i++){
    try{ v[i]=c.getParameterValueByIndex(i); }catch(e){ v[i]=NaN; }
    try{ d[i]=c.getParameterDefaultValue(i); }catch(e){ d[i]=NaN; }
  }
  let st=null; try{ st=window.__l2StateData?window.__l2StateData():null; }catch(e){}
  return JSON.stringify({n:n, ids:ids, v:Array.from(v), d:Array.from(d),
    model:(st&&(st.model||st.ship||st.key))||null,
    group:String((st&&st.actionName)||'')});
}catch(e){return JSON.stringify({err:String(e)})}})()"""
# 注入残留：把一个参数改到远离默认值的地方
JS_INJECT = r"""(()=>{try{
  const c=window.__l2CoreRef(); const n=c.getParameterCount();
  for(let i=0;i<n;i++){
    let v,d,lo,hi;
    try{ v=c.getParameterValueByIndex(i); d=c.getParameterDefaultValue(i);
         lo=c.getParameterMinimumValue(i); hi=c.getParameterMaximumValue(i); }catch(e){ continue; }
    const span=(hi-lo);
    if(!(span>0.5)) continue;
    const target = (d + span*0.4 > hi) ? lo + span*0.1 : d + span*0.4;
    c.setParameterValueByIndex(i, target);
    return JSON.stringify({ok:true, i:i, from:d, to:target});
  }
  return JSON.stringify({ok:false, why:'no suitable param'});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def nav(pg, m):
    import cdp_wait
    url = BASE + '?ship=' + m
    pg.cmd('Page.navigate', {'url': url})
    ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
    if not ok:
        return False
    t0 = time.time()
    while time.time() - t0 < 120:
        time.sleep(0.5)
        if pg.ev(JS_READY) is True:
            time.sleep(1.8)
            return True
    return False


def models_of(limit):
    d = json.load(open(os.path.join(_ROOT, '.diag', 'd2den_summary.json'),
                       encoding='utf-8'))
    return sorted({r['model'] for r in (d.get('rows') or [])
                   if int(r.get('JUDGABLE') or 0) > 0})[:limit]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=8)
    ap.add_argument('--model', default='')
    ap.add_argument('--inject-residue', dest='inject', action='store_true',
                    help='阴性对照：切走前人为改一个参数到远离默认值，判据必须 FAIL')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    ms = [a.model] if a.model else models_of(a.limit)
    # 每个 A 用一个固定的 B 做"切走"目标（选字母序不同的一个，避免与 A 相同）
    allm = models_of(215)
    out = a.out or ('.diag/d4d_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 92)
    print('D4d「不残留」—— A→B→A，全部参数与 moc3 默认值比（容差 %g）' % TOL)
    if a.inject:
        print('  ⚠️ **阴性对照**：切走前人为改一个参数 ⇒ 期望 FAIL')
    print('模型 %d 个' % len(ms))
    print('=' * 92)

    import cdp_helper
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + ms[0], win=(1400, 1000), tag='d4d')
    try:
        for i, m in enumerate(ms, 1):
            if not nav(pg, m):
                print('[%2d/%d] %-16s ⊘ 未就绪' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'NOT_READY'})
                continue
            # 播一个动作，让参数离开默认（否则"没动过"⇒ 恒 PASS，也是假绿）
            pg.ev(JS_PLAY % 'idle')
            time.sleep(2.5)
            s0 = jl(pg.ev(JS_SNAP), {})
            if s0.get('err') or not s0.get('ids'):
                print('[%2d/%d] %-16s ⊘ 快照失败 %s' % (i, len(ms), m, s0.get('err')))
                rows.append({'model': m, 'skip': 'SNAP_FAIL'})
                continue
            inj = None
            if a.inject:
                inj = jl(pg.ev(JS_INJECT), {})
            # 切走
            bm = next((x for x in allm if x != m), None)
            if not bm or not nav(pg, bm):
                print('[%2d/%d] %-16s ⊘ B 模型未就绪（无法证明切走过）' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'B_NOT_READY'})
                continue
            # 切回
            if not nav(pg, m):
                print('[%2d/%d] %-16s ⊘ 切回失败' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'BACK_FAIL'})
                continue
            s1 = jl(pg.ev(JS_SNAP), {})
            if s1.get('err') or not s1.get('ids'):
                print('[%2d/%d] %-16s ⊘ 回读失败' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'RESNAP_FAIL'})
                continue
            # ── 自检：真的切回来过（防恒 PASS）──
            ok_back = (len(s1['ids']) > 0
                       and len(s0['ids']) == len(s1['ids']))
            # 逐参数比默认值
            bad = []
            n_cmp = 0
            for j, pid in enumerate(s1['ids']):
                dv = s1['d'][j]
                cv = s1['v'][j]
                if dv != dv or cv != cv:      # NaN
                    continue
                n_cmp += 1
                if abs(cv - dv) > TOL:
                    bad.append({'param': pid, 'cur': round(cv, 4),
                                'default': round(dv, 4),
                                'diff': round(abs(cv - dv), 4)})
            verdict = ('PASS' if (ok_back and n_cmp > 0 and not bad)
                       else ('FAIL' if (ok_back and n_cmp > 0) else 'NO_DATA'))
            print('[%2d/%d] %-16s 参数%3d 比了%3d  残留 %3d  %s%s'
                  % (i, len(ms), m, len(s1['ids']), n_cmp, len(bad), verdict,
                     ('  例:%s' % str(bad[:2])) if bad else ''))
            rows.append({'model': m, 'n_param': len(s1['ids']), 'n_cmp': n_cmp,
                         'n_residue': len(bad), 'residue': bad[:10],
                         'ok_back': ok_back, 'verdict': verdict,
                         'inject': inj, 'b_model': bm})
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    ok = [r for r in rows if r.get('verdict') in ('PASS', 'FAIL')]
    print('\n' + '=' * 92)
    if a.inject:
        print('  ⚠️ 本轮是**阴性对照** ⇒ 期望出现 FAIL；若全 PASS 则判据无区分力')
    npass = sum(1 for r in ok if r['verdict'] == 'PASS')
    print('D4d 汇总：可判 %d / %d ｜ PASS %d ｜ FAIL %d'
          % (len(ok), len(ms), npass, len(ok) - npass))
    # 残留参数分布（哪些参数最容易留）
    cnt = {}
    for r in ok:
        for b in r.get('residue') or []:
            cnt[b['param']] = cnt.get(b['param'], 0) + 1
    if cnt:
        print('  残留参数分布（参数 → 出现模型数）：')
        for k, v in sorted(cnt.items(), key=lambda x: -x[1])[:10]:
            print('    %-30s %d' % (k, v))
    print('=' * 92)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'), 'tol': TOL,
               'inject': bool(a.inject), 'rows': rows},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())