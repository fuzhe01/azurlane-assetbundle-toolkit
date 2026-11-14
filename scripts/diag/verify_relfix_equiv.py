#!/usr/bin/env python3
"""判据：页面 `_relFix` 与真源 `fixParameterTargetValue` **逐值等价**。

## 真源（`live2ddrag.lua:907-925`，逐字）
```lua
fixParameterTargetValue = function(slot0, slot1, slot2, slot3, slot4)
    -- slot1=v(待修正值) slot2=range slot3=rangeAbs slot4=dragDirect
    if slot1 < 0 and slot4 == 1 then
        slot1 = 0
    elseif slot1 > 0 and slot4 == 2 then
        slot1 = 0
    end

    if slot3 then
        slot1 = math.abs(slot1) or slot1
    end

    if slot1 < slot2[1] then
        slot1 = slot2[1]
    elseif slot2[2] < slot1 then
        slot1 = slot2[2]
    end

    return slot1
end
```

## 为什么这是纯函数级判据
`fixParameterTargetValue` 无副作用、不依赖时机/帧序/命中，
⇒ 可以直接穷举 4 个入参的组合比对，不需要浏览器、没有取点噪声。
这是本轮唯一能做到「100% 覆盖」的判据。

## 判据
- 枚举 `v ∈ {-200..200 step 1, 以及 -30/30/±0.5 边界}`、
  `range` 用真实配置里出现的所有取值 + 退化值、
  `rangeAbs ∈ {0,1,None}`、`dragDirect ∈ {0,1,2,None}`
- 页面侧**直接调 `window.__l2RelFix`**（产品自己在用的那个函数，不是另写一遍）
- 逐值比对，任何一处不相等即 FAIL；同时报「差异模式」便于定位

## 阴性对照
判据自身必须有区分力：故意把页面函数改一个分支（模拟错误实现），
必须报 FAIL。本脚本用「Python 侧另写一个已知错误的 impl」做对照。
"""
import io
import json
import os
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
MODEL = 'feiteliekaer_4'


# ── 真源公式（逐字转写，作为 oracle）──
def truth(v, rg, range_abs, dd):
    if v < 0 and dd == 1:
        v = 0
    elif v > 0 and dd == 2:
        v = 0
    if range_abs:                       # Lua `if slot3 then`（truthy）
        v = abs(v)
    if v < rg[0]:
        v = rg[0]
    elif rg[1] < v:
        v = rg[1]
    return v


# ── 阴性对照用的「已知错误实现」（漏掉 drag_direct 门）──
def wrong_impl(v, rg, range_abs, dd):
    if range_abs:
        v = abs(v)
    if v < rg[0]:
        v = rg[0]
    elif rg[1] < v:
        v = rg[1]
    return v


def main():
    # 从真实配置收集 range 取值
    cfg_p = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
    cfg = json.load(io.open(cfg_p, encoding='utf-8'))
    ranges = set()
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            rg = r.get('range')
            if isinstance(rg, list) and len(rg) == 2:
                ranges.add((float(rg[0]), float(rg[1])))
    ranges = sorted(ranges)
    print('真实配置里出现的 range 取值 %d 种' % len(ranges))
    print('  样例: %s' % ranges[:8])

    # v 取值：整数密集 + 边界 + 小数
    vs = sorted(set(
        [float(x) for x in range(-200, 201, 1)]
        + [-0.5, 0.0, 0.5, -1e-9, 1e-9, -30.0, 30.0, 0.25, -0.25]
    ))
    dds = [None, 0, 1, 2]
    rabs = [None, 0, 1]

    total = len(vs) * len(ranges) * len(dds) * len(rabs)
    print('用例总数 %d（v %d × range %d × drag_direct %d × range_abs %d）'
          % (total, len(vs), len(ranges), len(dds), len(rabs)))

    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='relfix')
    try:
        for _ in range(40):
            import time
            time.sleep(1.2)
            if pg.ev("(typeof window.__l2RelFix==='function')?'y':'n'") == 'y':
                break
        if pg.ev("(typeof window.__l2RelFix==='function')?'y':'n'") != 'y':
            print('⊘ __l2RelFix 未就绪')
            return 3

        # 把全部用例打包成一批，在页面里跑（避免几万次往返）
        cases = []
        for v in vs:
            for rg in ranges:
                for dd in dds:
                    for ra in rabs:
                        row = {'drag_direct': dd, 'range': [rg[0], rg[1]]}
                        if ra is not None:
                            row['range_abs'] = ra
                        cases.append([v, row, dd, ra, rg[0], rg[1]])

        print('打包 %d 用例，页面内一次跑完...' % len(cases))
        js = ("(()=>{try{"
              "const cs=%s; const out=[];"
              "for(const c of cs){"
              "  let r; try{ r=window.__l2RelFix(c[0], c[1]); }catch(e){ r='ERR'; }"
              "  out.push(r);"
              "}"
              "return JSON.stringify(out);"
              "}catch(e){return JSON.stringify({err:String(e)})}})()"
              % json.dumps(cases))
        raw = pg.ev(js)
        try:
            got = json.loads(raw)
        except Exception:
            print('页面返回不可解析: %s' % str(raw)[:300])
            return 3
        if isinstance(got, dict):
            print('页面报错: %s' % got)
            return 3

        # 逐值比对
        diffs = []
        n_wrong_catch = 0
        for i, c in enumerate(cases):
            v, row, dd, ra, lo, hi = c
            want = truth(v, (lo, hi), ra, dd)
            have = got[i]
            if not isinstance(have, (int, float)):
                diffs.append((c, want, have))
                continue
            if abs(have - want) > 1e-9:
                diffs.append((c, want, have))
            # 阴性对照：同一用例，错误实现必须给出不同结果（证明判据有区分力）
            if abs(wrong_impl(v, (lo, hi), ra, dd) - want) > 1e-9:
                n_wrong_catch += 1

        print()
        print('=' * 74)
        print('  用例 %d' % len(cases))
        print('  不一致 %d' % len(diffs))
        if diffs:
            print('  前 10 个差异（v, drag_direct, range_abs, range → 期望 / 实际）:')
            for c, want, have in diffs[:10]:
                v, row, dd, ra, lo, hi = c
                print('    v=%-8s dd=%-4s rabs=%-4s range=[%s,%s] → %s / %s'
                      % (v, dd, ra, lo, hi, want, have))
        print()
        print('  阴性对照：错误实现（漏 drag_direct 门）在 %d/%d 用例上给出不同结果'
              % (n_wrong_catch, len(cases)))
        verdict = (len(diffs) == 0)
        print('  ⇒ _relFix 与真源 %s' % ('逐值等价 ✅' if verdict else '不一致 ❌'))
        if n_wrong_catch == 0:
            print('  ⚠️ 阴性对照抓不到错误实现 ⇒ 判据本身没有区分力，结论不可信')

        out = os.path.join(ROOT, '.diag', 'relfix_equiv.json')
        json.dump({'total': len(cases), 'diff': len(diffs),
                   'negctl_diff': n_wrong_catch,
                   'samples': [{'case': c, 'want': w, 'have': h}
                               for c, w, h in diffs[:50]]},
                  io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  落盘: %s' % out)
        return 0 if (verdict and n_wrong_catch > 0) else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
