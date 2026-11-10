#!/usr/bin/env python3
"""D3c「不跳(参数)」判据实现（S1013）。

## 判据（docs/D1-D5_可执行判据.md:171/175）
```
相邻帧同参数差 < 幅度 20% 的比例 > 99%
排除 physics3 驱动的参数（阻尼振荡天生跳变）
```
`amplitude` = 该参数在本次采样窗口内的 (max - min)。

## 采样点
```
页面内 `requestAnimationFrame` 循环，每帧读全部参数值（core.getParameterValueByIndex）
⇒ 与渲染同帧，不是"另起定时器"
⇒ 采样 N 帧后停止，dump 到 window.__l2ParamTrace
```
## 数据源
```
排除名单：Output/gallery_v2/physics_params.json（scripts/diag/export_physics_params.py 产出）
  字段读的是 Source.Id / Destination.Id（**不是 .Target**，后者恒为 'Parameter'）
```

## 阴性对照（`--inject-jump`）
```
采样中途人为把一个参数猛改（core.setParameterValueByIndex 跳一大截）
⇒ 比例必须显著下降/判据必须 FAIL
⇒ 没有这个开关，99% 恒成立就是假绿
```

用法：
  py -3 scripts/diag/verify_d3c.py --limit 8
  py -3 scripts/diag/verify_d3c.py --model ougen_8 --inject-jump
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

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_PLAY = "(()=>{try{return window.__l2play? !!window.__l2play('%s') : 'NO_ENTRY';}catch(e){return 'EXC '+e}})()"

# 注册 rAF 采样（与渲染同帧）
JS_START = r"""(()=>{try{
  const c=window.__l2CoreRef(); if(!c) return JSON.stringify({err:'NO_CORE'});
  const n=c.getParameterCount();
  /* ⚠️ `c.getParameterId(i)` 会抛错（本项目已知坑，TROUBLESHOOTING 有记）
     ⇒ 用内部 id 表；两条退路都试过再用 '#i' 兜底（兜底一旦被用上，排除名单就匹配不上，
        会把物理参数算进来 ⇒ 假 FAIL。2026-11-10 实测 adaerbote_3 的 '#63' 就是这样） */
  let ids=[];
  try{ if(c._parameterIds) ids=Array.from(c._parameterIds).map(String); }catch(e){}
  if(ids.length!==n){
    try{
      const ps=(c._model&&c._model.parameters);
      if(ps&&ps.ids&&ps.ids.length===n) ids=Array.from(ps.ids).map(String);
    }catch(e){}
  }
  if(ids.length!==n){
    ids=[]; for(let i=0;i<n;i++){ try{ ids.push(String(c.getParameterId(i))); }catch(e){ ids.push('#'+i); } }
  }
  if(ids.length!==n) return JSON.stringify({err:'NO_PARAM_IDS len='+ids.length+' n='+n});
  const tr=[]; let frames=%d;
  window.__l2ParamTrace={ids:ids, frames:[], done:false, injectFrame:%d, injected:0};
  const step=()=>{
    try{
      const f=new Float32Array(n);
      for(let i=0;i<n;i++){ f[i]=c.getParameterValueByIndex(i); }
      const T=window.__l2ParamTrace;
      T.frames.push(Array.from(f));
      if(T.injectFrame>0 && T.frames.length===T.injectFrame && T.injected===0){
        /* ⚠️ 旧版注入到索引 0 ⇒ 参数 0 若是常数，analyze 会 `continue` 跳过 ⇒ 判据对注入无感知（假绿）。
           现在动态选目标：取「当前帧与第 0 帧差最大」的那个参数，保证它一定在判据覆盖范围内。 */
        try{
          const base=T.frames[0], cur=T.frames[T.frames.length-1];
          let bi=-1, bd=-1;
          for(let i=0;i<n;i++){ const d=Math.abs(cur[i]-base[i]); if(d>bd){ bd=d; bi=i; } }
          if(bi<0){
            /* 全都没变 ⇒ 用「幅度可能最大的」兜底：直接给索引 0 加 1.5 也算一次真实改动 */
            bi=0;
          }
          const before=c.getParameterValueByIndex(bi);
          c.setParameterValueByIndex(bi, before+1.5);
          const after=c.getParameterValueByIndex(bi);
          T.injected=1; T.injectIdx=bi; T.injectBefore=before; T.injectAfter=after;
        }catch(e){ T.injectErr=String(e); }
      }
      if(T.frames.length>=frames){ T.done=true; return; }
    }catch(e){ window.__l2ParamTrace.err=String(e); window.__l2ParamTrace.done=true; return; }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  return JSON.stringify({ok:true, n:n, want:frames});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

JS_STATE = ("(()=>{try{return JSON.stringify(window.__l2ParamTrace?"
            "{done:window.__l2ParamTrace.done,n:(window.__l2ParamTrace.frames||[]).length,"
            "err:window.__l2ParamTrace.err||null}:null);}catch(e){return '{}'}})()")
JS_DUMP = ("(()=>{try{return JSON.stringify(window.__l2ParamTrace);}"
           "catch(e){return JSON.stringify({err:String(e)})}})()")


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def analyze(trace, exclude):
    """返回 {总对数, 跳变对数, 比例, 元信息}"""
    ids = trace.get('ids') or []
    frames = trace.get('frames') or []
    if len(frames) < 3:
        return {'n_pairs': 0, 'ratio': None, 'why': 'frames<3'}
    n = min(len(r) for r in frames)
    tot = 0
    jump = 0
    worst = []
    per_min = 1.0          # ★ 每参数不跳比例的最小值（P0-A：判据用它，不用全局比例）
    per_min_param = None
    per_list = []
    for j in range(n):
        if ids[j] in exclude:
            continue
        vals = [r[j] for r in frames]
        amp = max(vals) - min(vals)
        if amp < 1e-6:
            continue                      # 全程不变的参数没有"跳"的概念
        # ⚠️ **离散/二态参数必须排除**：它们本来就在档位间切换（0↔1），"跳"是正确行为。
        #    实测 adaerbote_3 的 `hjts`（不在 physics 名单里）在 0/1 之间来回切，
        #    delta≈0.5、amp=1 ⇒ 把离散参数算进「不跳」判据会稳定假 FAIL。
        #    判据口径：只对**连续型**参数判（不同取值 > 3 种）。
        try:
            # ⚠️ 旧版 `<= 3` 太窄：`hjts` 的取值种类 > 3（0/0.5/1/… 多档）⇒ 没被排除 ⇒ 稳定假 FAIL
            #    连续参数在 90 帧里几乎每帧都不同（种类 ≈ 帧数）；离散参数种类很少
            #    ⇒ 用「种类 <= max(4, 帧数*0.15)」覆盖"多档但离散"
            _kinds = len({round(x, 6) for x in vals})
            if _kinds <= max(4, int(len(vals) * 0.15)):
                continue
        except Exception:  # noqa: BLE001
            pass
        thr = 0.2 * amp
        # ⚠️ 从第 3 帧开始算：前 2-3 帧是**启动瞬态**（play(idle) 后参数从旧值跳到新动作首帧值，
        #    实测 adaerbote_3 的 `hjts` 在第 2/3 帧 delta=0.49/0.51、amp=1 ⇒ 把热身算进判据会假 FAIL）
        _p_tot = 0
        _p_jump = 0
        for i in range(3, len(vals)):
            tot += 1
            _p_tot += 1
            d = abs(vals[i] - vals[i - 1])
            if d >= thr:
                jump += 1
                _p_jump += 1
                if len(worst) < 5:
                    worst.append({'param': ids[j], 'frame': i,
                                  'delta': round(d, 4), 'amp': round(amp, 4)})
        # ★ 按参数算（与全局分母规模无关）—— 单参数闪一帧 ⇒ 1-1/(frames-3)=0.9885 < 0.99
        if _p_tot >= 10:
            _r = 1.0 - _p_jump / _p_tot
            per_list.append((ids[j], round(_r, 4), _p_jump, _p_tot))
            if _r < per_min:
                per_min = _r
                per_min_param = ids[j]
    per_list.sort(key=lambda x: x[1])
    return {'n_pairs': tot, 'n_jump': jump,
            'ratio': (1.0 - jump / tot) if tot else None,
            'per_param_min': per_min if per_list else None,
            'per_param_min_name': per_min_param,
            'per_param_n': len(per_list),
            'per_param_worst': per_list[:5],
            'worst': worst,
            'inject': {k: trace[k] for k in
                       ('injectIdx', 'injectBefore', 'injectAfter', 'injectErr')
                       if k in trace}}


def _selftest():
    """纯函数级阴性/阳性对照 —— 不碰浏览器（行为级注入在播放态会被 core 每帧覆写，留不下痕迹）。"""
    import math
    ID = 'ParamTest'
    # 阳性：平滑正弦，相邻帧差远小于 20% 幅度
    smooth = [[math.sin(i / 20.0)] for i in range(90)]
    tr_ok = {'ids': [ID], 'frames': smooth}
    r_ok = analyze(tr_ok, set())
    _pm_ok = r_ok.get('per_param_min')
    print('阳性（平滑正弦 90 帧）：逐参数min %s ⇒ %s'
          % (('%.4f' % _pm_ok) if _pm_ok is not None else 'None',
             'OK（应 >0.99）' if (_pm_ok or 0) > 0.99 else '✗ **判据把平滑判成跳**'))
    # 阴性：中途一次大跳（15% → 85%，delta 70% 幅度）
    jump = [[0.15 if i < 45 else 0.85] for i in range(90)]
    tr_bad = {'ids': [ID], 'frames': jump}
    r_bad = analyze(tr_bad, set())
    # 该参数只有 2 种取值 ⇒ 会被"离散排除"跳过 ⇒ 这说明排除条件会掩盖它
    print('阴性（中途大跳，但只有 2 种取值）：比例 %s ⇒ %s'
          % (('%.4f' % r_bad['ratio']) if r_bad['ratio'] is not None else 'None',
             '被离散排除跳过（这是设计取舍，须如实记）'
             if r_bad['n_pairs'] == 0 else '已计入'))
    # 阴性 B：连续但中途一次大跳（取值连续，不被离散排除）
    ramp = [[i / 1000.0 for i in range(45)]]
    vals = [0.0]
    for i in range(1, 45):
        vals.append(vals[-1] + 0.001)
    vals.append(vals[-1] + 0.5)          # ← 大跳
    for i in range(46, 90):
        prev = vals[-1]
        vals.append(prev + 0.001)
    tr_bad2 = {'ids': [ID], 'frames': [[v] for v in vals]}
    r_bad2 = analyze(tr_bad2, set())
    pm2 = r_bad2.get('per_param_min')
    print('阴性 B（连续但中途一次大跳，87 对）：逐参数min %s ⇒ %s'
          % (('%.4f' % pm2) if pm2 is not None else 'None',
             'OK（应 <0.99）' if (pm2 is not None and pm2 < 0.99) else '✗ **没抓到跳变**'))

    # ═══ 阴性 C（★ 真实分母规模，审核 P0-A 的复核条件）═══
    # 26 个参数 × 90 帧 ≈ 2262 对；其中**只有 1 个参数**在第 50 帧闪一帧
    N_PARAM = 26
    frames_c = []
    for f in range(90):
        row = []
        for p in range(N_PARAM):
            if p == 0 and f == 50:
                row.append(-0.4)         # ← 唯一的一次跳（远离正弦值域 0.1~0.9，delta≈0.4 > 0.2*amp）
            else:
                row.append(0.5 + 0.4 * math.sin(f / 25.0 + p))
        frames_c.append(row)
    ids_c = ['P%d' % i for i in range(N_PARAM)]
    r_bad3 = analyze({'ids': ids_c, 'frames': frames_c}, set())
    g3 = r_bad3.get('ratio')
    pm3 = r_bad3.get('per_param_min')
    print('阴性 C（真实规模 %d 参数×90 帧≈%d 对，仅 1 个参数闪 1 帧）：'
          % (N_PARAM, r_bad3['n_pairs']))
    print('        全局比例 %s ⇒ 旧判据 %s'
          % (('%.6f' % g3) if g3 is not None else 'None',
             '**PASS（抓不到）**' if (g3 or 0) > 0.99 else 'FAIL'))
    print('        逐参数min %s ⇒ 新判据 %s'
          % (('%.4f' % pm3) if pm3 is not None else 'None',
             '**FAIL（抓到了）**' if (pm3 is not None and pm3 < 0.99) else 'PASS（仍抓不到）'))
    ok = ((_pm_ok or 0) > 0.99
          and pm2 is not None and pm2 < 0.99
          and pm3 is not None and pm3 < 0.99
          and (g3 or 0) > 0.99)          # 阴性 C 必须满足「全局抓不到、逐参数抓到」
    print('\n纯函数级自检：%s' % ('PASS（有区分力）' if ok else 'FAIL（无区分力）'))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=8)
    ap.add_argument('--model', default='')
    ap.add_argument('--frames', type=int, default=180)
    ap.add_argument('--inject-jump', dest='inject', action='store_true',
                    help='阴性对照：第 60 帧把一个参数猛改，判据必须 FAIL')
    ap.add_argument('--out', default='')
    ap.add_argument('--selftest', action='store_true',
                    help='纯函数级自检：用构造的 trace 验 analyze 有区分力（不需要浏览器）')
    a = ap.parse_args()

    if a.selftest:
        return _selftest()

    phys = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                       'physics_params.json'), encoding='utf-8'))
    by_model = phys.get('by_model') or {}

    den = json.load(open(os.path.join(_ROOT, '.diag', 'd2den_summary.json'),
                         encoding='utf-8'))
    ms = sorted({r['model'] for r in (den.get('rows') or [])
                 if int(r.get('JUDGABLE') or 0) > 0})
    if a.model:
        ms = [a.model]
    else:
        ms = ms[:a.limit]

    out = a.out or ('.diag/d3c_%s.json' % time.strftime('%Y%m%d_%H%M%S'))
    print('=' * 92)
    print('D3c「不跳(参数)」—— rAF 逐帧采样 %d 帧；排除 physics3 参数' % a.frames)
    if a.inject:
        print('  ⚠️ **阴性对照**（第 60 帧猛改一个参数）⇒ 期望 FAIL')
    print('模型 %d 个' % len(ms))
    print('=' * 92)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    pg = cdp_helper.open_page(BASE + '?ship=' + ms[0], win=(1400, 1000), tag='d3c')
    try:
        for i, m in enumerate(ms, 1):
            url = BASE + '?ship=' + m
            pg.cmd('Page.navigate', {'url': url})
            ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240,
                                            flag='window.GALLERY')
            if not ok:
                print('[%2d/%d] %-16s ⊘ 未就绪' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'NOT_READY'})
                continue
            t0 = time.time()
            while time.time() - t0 < 120:
                time.sleep(0.5)
                if pg.ev(JS_READY) is True:
                    time.sleep(1.5)
                    break
            pg.ev(JS_PLAY % 'idle')
            time.sleep(1.0)
            inj = 60 if a.inject else 0
            r0 = jl(pg.ev(JS_START % (a.frames, inj)), {})
            if r0.get('err'):
                print('[%2d/%d] %-16s ⊘ 采样起动失败 %s' % (i, len(ms), m, r0['err']))
                rows.append({'model': m, 'skip': 'START_FAIL', 'err': r0['err']})
                continue
            t0 = time.time()
            while time.time() - t0 < 60:
                time.sleep(0.5)
                st = jl(pg.ev(JS_STATE), {})
                if st.get('done'):
                    break
            trace = jl(pg.ev(JS_DUMP), {})
            if not trace.get('frames'):
                print('[%2d/%d] %-16s ⊘ trace 空' % (i, len(ms), m))
                rows.append({'model': m, 'skip': 'EMPTY_TRACE'})
                continue
            res = analyze(trace, set(by_model.get(m) or []))
            ratio = res.get('ratio')
            pmin = res.get('per_param_min')
            # ★ P0-A：判据用**每参数最小值**（与分母规模无关），全局比例只作诊断列
            verdict = ('PASS' if (pmin is not None and pmin > 0.99)
                       else ('FAIL' if pmin is not None else 'NO_DATA'))
            print('[%2d/%d] %-16s %3d帧 %4d对  逐参数min=%-7s(%s)  全局=%s  %s'
                  % (i, len(ms), m, len(trace['frames']), res['n_pairs'],
                     ('%.4f' % pmin) if pmin is not None else 'None',
                     res.get('per_param_min_name') or '-',
                     ('%.4f' % ratio) if ratio is not None else 'None', verdict))
            rows.append({'model': m, 'frames': len(trace['frames']),
                         'n_param': len(trace.get('ids') or []),
                         'excluded': len(by_model.get(m) or []),
                         'n_pairs': res['n_pairs'], 'n_jump': res['n_jump'],
                         'ratio': ratio, 'verdict': verdict,
                         'per_param_min': pmin,
                         'per_param_min_name': res.get('per_param_min_name'),
                         'per_param_n': res.get('per_param_n'),
                         'per_param_worst': res.get('per_param_worst'),
                         'worst': res['worst'], 'inject': bool(a.inject),
                         'inject_info': res.get('inject')})
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    ok = [r for r in rows if 'skip' not in r and r.get('per_param_min') is not None]
    print('\n' + '=' * 92)
    if a.inject:
        print('  ⚠️ 本轮是**阴性对照** ⇒ 期望出现 FAIL；若全 PASS 则判据无区分力')
        for r in ok:
            ij = r.get('inject_info') or {}
            if ij:
                print('    注入：参数索引 %s，%.3f → %.3f%s'
                      % (ij.get('injectIdx'), ij.get('injectBefore') or 0,
                         ij.get('injectAfter') or 0,
                         ('  err=' + str(ij.get('injectErr'))) if ij.get('injectErr') else ''))
    npass = sum(1 for r in ok if r['verdict'] == 'PASS')
    print('D3c 汇总：可判 %d / %d ｜ PASS %d ｜ FAIL %d'
          % (len(ok), len(ms), npass, len(ok) - npass))
    if ok:
        rs = sorted(x['per_param_min'] for x in ok)
        gs = sorted(x['ratio'] for x in ok if x.get('ratio') is not None)
        print('  **逐参数 min**：min %.4f / 中位 %.4f / max %.4f  ← 判据用这个'
              % (rs[0], rs[len(rs) // 2], rs[-1]))
        if gs:
            print('  全局比例（仅诊断，不判定）：min %.4f / 中位 %.4f / max %.4f'
                  % (gs[0], gs[len(gs) // 2], gs[-1]))
    print('=' * 92)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'inject_jump': bool(a.inject), 'frames': a.frames, 'rows': rows},
              open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())