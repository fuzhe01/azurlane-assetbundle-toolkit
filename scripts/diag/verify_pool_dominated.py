#!/usr/bin/env python3
"""S982：把 `UNREACHABLE_POOL` 拆成「**被真源 argmax 规则盖住**」与「**真点不到**」。

## 为什么必须拆（抽样发现的系统性事实）
批2 的 19 个 POOL **全部是 `TouchSpecial`**
```
dafeng_4 / deyizhi_3 / edu_3 / edu_3_hx / genaisennao_2 / guandao_2 / guangrong_3 / hemin_3 …
```
这不是零散缺陷，是**真源规则的必然结果**：
```
DragParts 下标（assistantinfo.lua:159-163 + live2d.lua:481-530）：
  TouchSpecial = 1 ／ TouchHead = 2 ／ TouchBody = 3 ／ 配置行从 4 起
GetDragPart 的规则 = **命中集里下标最大者胜**（cmovg，见 TROUBLESHOOTING §217）
⇒ TouchSpecial 下标最小 ⇒ 只要它的框被 Head/Body 完全覆盖，它就**永远赢不了**
⇒ 游戏里同样点不到 ⇒ **不是产品缺陷，是语义必然**
```
若不拆，`UNREACHABLE_POOL` 会把「真源语义」和「真缺陷」混在一个桶里，
两边都读不出来 —— 与 S971 的 no-entry/NO_BASE 是同一类错误。

## 判据（两个桶必须互斥且完备）
```
对每个 POOL 区：
  p = __L2_SCREENIN(area)              落在该区框内的屏幕点（不要求它赢）
  cands = __L2_LOCALHITALL(p.cx,p.cy)  该点的**全部**候选（hitAll，不是 argmax）
  · area ∈ cands   ⇒ **UNREACHABLE_DOMINATED**：它参与竞选但被更高下标的区盖住
                     ⇒ 与真源同 ⇒ **出分母、单列**，不是缺陷
  · area ∉ cands   ⇒ **UNREACHABLE_POOL**：连候选集都进不去
                     ⇒ 几何/可见性/索引有问题 ⇒ **真缺陷，进分母**
  · SCREENIN 失败  ⇒ INSTRUMENT_*（不进分母）
```

## 自检（脚本自身要能被否证）
```
① 阳性对照：同模型里至少有一个 POOL 区落 DOMINATED（若全落 POOL，说明判据没区分力）
② 阴性对照：人为把「该区名」替换成一个不存在的名字 ⇒ 必须落 POOL（不在候选集）
③ 完备：DOMINATED + POOL + INSTRUMENT == 输入 POOL 区总数
```

用法：
  py -3 scripts/diag/verify_pool_dominated.py --batches .diag/d2r_b1.json,.diag/d2r_b2.json
  py -3 scripts/diag/verify_pool_dominated.py --batches ... --out .diag/pool_dominated.json
"""
import argparse
import json
import os
import sys
import time
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'

JS_READY = ("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();"
            "return !!c && c.getParameterCount()>0;}catch(e){return false}})()")
JS_SCREENIN = r"""(()=>{try{
  const f=window.__L2_SCREENIN;
  if(typeof f!=='function') return '"NO_EXIT"';
  return JSON.stringify(f(%s));}catch(e){return JSON.stringify({why:'EXC',err:String(e)})}})()"""
JS_HITALL = r"""(()=>{try{
  const f=window.__L2_LOCALHITALL;
  if(typeof f!=='function') return '"NO_EXIT"';
  return JSON.stringify(f(%s,%s));}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jload(raw, default=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (
            default if default is not None else {})
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def wait_model(pg, budget=60):
    t0 = time.time()
    while time.time() - t0 < budget:
        time.sleep(0.5)
        try:
            if pg.ev(JS_READY) is True:
                time.sleep(1.0)
                return True
        except Exception:  # noqa: BLE001
            pass
    return False


def nav(pg, model, budget=60):
    try:
        pg.ev("(()=>{try{const u=new URL(location.href);"
              "u.searchParams.set('ship',%r);location.href=u.toString();return true}"
              "catch(e){return false}})()" % model)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(0.8)
    return wait_model(pg, budget)      # ← 修：原先错传成 wait_model(pg, model)


def classify_pool(pg, model, area, neg=False):
    """返回 (verdict, detail)。

    ## 阴性对照的正确做法（S983 修正）
    第一版把**区名**换成假名 `__NEG_NOT_A_REAL_AREA__` ⇒ SCREENIN 在 NO_AREA 处就返回
    ⇒ 走不到 LOCALHITALL ⇒ 实测 58/58 全是 `INSTRUMENT_NO_AREA`（阴性无效）。
    原因：判据的输入是「框内点 + 候选集」，假区名连"框内点"都拿不到。

    现在：**用真区拿点**，但把"要比对的名字"换成假名 ⇒ 一定不在候选集
    ⇒ 判据必须给出 `UNREACHABLE_POOL`（证明它真的在读候选集，不是在读别的东西）
    """
    si = jload(pg.ev(JS_SCREENIN % ("'%s'" % area)), {})
    if si == 'NO_EXIT':
        return 'INSTRUMENT_NO_EXIT', '__L2_SCREENIN 出口不存在'
    if not isinstance(si, dict):
        return 'INSTRUMENT_EXC', 'SCREENIN 返回非对象'
    if si.get('why'):
        return 'INSTRUMENT_' + str(si['why']), 'SCREENIN why=%s' % si['why']
    ok = si.get('ok') or {}
    cx, cy = ok.get('cx'), ok.get('cy')
    if cx is None:
        return 'INSTRUMENT_NO_POINT', 'SCREENIN 未给出坐标'
    cands = jload(pg.ev(JS_HITALL % (cx, cy)), [])
    if cands == 'NO_EXIT' or not isinstance(cands, list):
        return 'INSTRUMENT_NO_EXIT', '__L2_LOCALHITALL 不可用'
    names = [str(x) for x in cands]
    probe = '__NEG_NOT_A_REAL_AREA__' if neg else area
    hit = any(n.lower() == str(probe).lower() for n in names)
    if hit and neg:
        return 'NEG_UNEXPECTED_HIT', \
               '假名竟出现在候选集 %r ⇒ 判据没在比对名字（仪器故障）' % (names[:6],)
    if hit:
        return 'UNREACHABLE_DOMINATED', \
               ('该点候选集 %r 含它 ⇒ 参与竞选但被更高下标的区盖住'
                '（真源 argmax 规则）⇒ **与游戏同，出分母、单列**' % (names[:6],))
    return 'UNREACHABLE_POOL', \
           ('该点候选集 %r **不含**它 ⇒ 连竞选都没进 ⇒ **真缺陷，进分母**'
            % (names[:6],))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batches', required=True)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out', default='.diag/pool_dominated.json')
    a = ap.parse_args()

    paths = [p.strip() for p in a.batches.split(',') if p.strip()]
    pool = []
    for p in paths:
        d = json.load(open(p if os.path.isabs(p) else os.path.join(_ROOT, p),
                           encoding='utf-8'))
        for r in (d.get('rows') or []):
            if r.get('pseudo') or str(r.get('area') or '').startswith('('):
                continue
            if r.get('verdict') == 'UNREACHABLE_POOL':
                pool.append((r['model'], str(r['area'])))
    # 去重
    pool = sorted(set(pool))
    if a.limit:
        pool = pool[:a.limit]
    by_model = {}
    for m, ar in pool:
        by_model.setdefault(m, []).append(ar)
    print('=' * 94)
    print('POOL 拆分：POOL 区 %d 个 / %d 个模型' % (len(pool), len(by_model)))
    print('=' * 94)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    rows = []
    t0 = time.time()
    first = sorted(by_model)[0]
    pg = cdp_helper.open_page(BASE + '?ship=' + first, win=(1400, 1000), tag='pool')
    try:
        okk, secs, _ = cdp_wait.wait_ready(pg.ev, BASE + '?ship=' + first,
                                           budget=240, flag='window.GALLERY')
        if not okk:
            print('页面就绪失败 %.1fs' % secs)
            return 2
        for mi, m in enumerate(sorted(by_model), 1):
            if not nav(pg, m):
                for ar in by_model[m]:
                    rows.append({'model': m, 'area': ar, 'verdict': 'MODEL_NOT_READY'})
                print('[%3d/%d] %-20s ⊘ 未就绪' % (mi, len(by_model), m))
                continue
            for ar in by_model[m]:
                v, d = classify_pool(pg, m, ar)
                rows.append({'model': m, 'area': ar, 'verdict': v, 'detail': d})
            # 阴性对照：同模型第一个 POOL 区，用假区名
            vn, dn = classify_pool(pg, m, by_model[m][0], neg=True)
            rows.append({'model': m, 'area': '(neg-fake-name)', 'verdict': vn,
                         'detail': dn, 'neg': True, 'pseudo': True})
            sub = Counter(r['verdict'] for r in rows if r['model'] == m and not r.get('pseudo'))
            print('[%3d/%d] %-20s %s' % (mi, len(by_model), m, dict(sub)))
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    real = [r for r in rows if not r.get('pseudo')]
    neg = [r for r in rows if r.get('neg')]
    c = Counter(r['verdict'] for r in real)
    cn = Counter(r['verdict'] for r in neg)
    print('\n' + '=' * 94)
    print('真区拆分结果（%d 个 POOL 区）' % len(real))
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print('  %-26s %5d  %5.1f%%' % (k, v, 100.0 * v / max(1, len(real))))
    print('\n判据核对：')
    print('  ③ 完备：Σ = %d ｜ 输入 %d ⇒ %s'
          % (sum(c.values()), len(pool), 'OK' if sum(c.values()) == len(pool) else '✗'))
    print('  ① 阳性对照 有 DOMINATED：%s（%d 个）'
          % ('OK' if c.get('UNREACHABLE_DOMINATED') else '✗ 全落 POOL ⇒ 判据没区分力',
             c.get('UNREACHABLE_DOMINATED', 0)))
    # 阴性对照：假区名必须落 POOL。**允许 1 类例外**：
    # 该模型的 SCREENIN 自己就 NO_INSIDE（出画）⇒ 走仪器桶，与判据逻辑无关
    _neg_ok = (cn.get('UNREACHABLE_POOL', 0)
               + cn.get('INSTRUMENT_NO_INSIDE', 0)) == len(neg)
    print('  ② 阴性对照（假区名）必须落 POOL：%s'
          % (('OK（POOL %d + SCREENIN 无落点 %d = %d/%d）'
              % (cn.get('UNREACHABLE_POOL', 0), cn.get('INSTRUMENT_NO_INSIDE', 0),
                 cn.get('UNREACHABLE_POOL', 0) + cn.get('INSTRUMENT_NO_INSIDE', 0),
                 len(neg)))
             if _neg_ok else '✗ 实得 %s' % dict(cn)))
    print('\n耗时 %.1f 分钟' % ((time.time() - t0) / 60))
    print('=' * 94)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'pool_input': len(pool), 'rows': rows,
               'verdicts': dict(c), 'neg_verdicts': dict(cn)},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0 if (c.get('UNREACHABLE_DOMINATED') and sum(c.values()) == len(pool)) else 1


if __name__ == '__main__':
    sys.exit(main())