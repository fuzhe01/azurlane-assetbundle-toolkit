"""对比新旧两套数据链，评估切换到 l2d_behavior 的安全性。

## 要回答
① 两套数据的差异**哪边对**
② 切换会不会丢失 map 里有、behavior 里没有的数据
③ 有没有跨皮肤污染

## 判据
对每个有差异的模型，回到**真源**（ship_l2d.json + ship_skin_template.json）判：
  · 真源该 skin 有几个 circle 行
  · behavior 有几个 state_toggle
  · map 有几个 circle
  · 三者对不上时，以真源为准判谁错
"""
import io
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

R = r'D:\azurlane-assetbundle-toolkit'
BEH = os.path.join(R, 'Output', 'gallery_v2', 'l2d_behavior')
MP = os.path.join(R, 'Output', 'gallery_v2', 'ship_l2d_map.json')
SRC = os.path.join(R, 'inputs', 'azdata', 'ship_l2d.json')
TPL = os.path.join(R, 'inputs', 'azdata', 'ship_skin_template.json')


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


def main():
    tpl = load(TPL)
    src = load(SRC)
    rows = src if isinstance(src, list) else list(src.values())
    mp = load(MP)

    by_paint = defaultdict(set)
    for k, v in tpl.items():
        if isinstance(v, dict):
            p = str(v.get('painting') or '')
            if p:
                by_paint[p].add(int(k))

    verdicts = []
    for f in sorted(os.listdir(BEH)):
        if not f.endswith('.json') or f == '_index.json':
            continue
        m = f[:-5]
        beh = load(os.path.join(BEH, f))
        # `_index.json` 是模型名列表（不是行为对象）；旧版没过滤，
        # 拿它当 dict 用会 AttributeError: 'list' object has no attribute 'get'
        if not isinstance(beh, dict):
            continue
        beh_params = set()
        for z, zz in (beh.get('zones') or {}).items():
            for e in zz.get('effects') or []:
                if e.get('kind') == 'state_toggle' and e.get('param'):
                    beh_params.add(e['param'])

        sids = by_paint.get(m, set())
        src_params = set()
        for r in rows:
            if not isinstance(r, dict):
                continue
            if r.get('ship_skin_id') not in sids:
                continue
            at = r.get('action_trigger')
            p = r.get('parameter')
            if not p or str(p) == 'empty':
                continue
            # ═══ 🔴 2026-12-09 修判据：circle 有**两条**真源通道 ═══
            # ## 缺陷（本判据曾把 bisimai_4 误报成 map 多一条）
            # ```
            # 原判据：只有 action_trigger.circle == true 才算 circle
            # 实测 bisimai_4/TouchDrag6：
            #   action_trigger = ""（空，无 circle 标记）
            #   offset_circle  = {"pos":[4.95,3.4,0],"start":0}   range=[0,4]
            # ⇒ 按原判据它不算 circle ⇒ 判 map"多出一条"
            # ```
            # ## 真源依据（build_ship_l2d_map.py §301）
            # ```
            # 真源 updateCircleDrag 前置：if not slot0.offsetCirclePos then return
            # ⇒ **只要 offset_circle 存在，就按圆盘处理**，与 type / offset_x 无关
            # ```
            # ⇒ circle 的两条通道都要认：`action_trigger.circle` **或** `offset_circle.pos`
            _is_circle = isinstance(at, dict) and at.get('circle') is True
            if not _is_circle:
                _oc = r.get('offset_circle')
                if _oc not in (None, '', '0', 0, '{}', '[]'):
                    try:
                        _oco = json.loads(_oc) if isinstance(_oc, str) else _oc
                    except Exception:
                        _oco = None
                    if isinstance(_oco, dict) and _oco.get('pos'):
                        _is_circle = True
            if _is_circle:
                src_params.add(str(p))

        mp_params = set()
        for r in (mp.get(m) or []):
            if r.get('kind') == 'circle' and r.get('param'):
                mp_params.add(r['param'])

        if beh_params == mp_params:
            continue

        # 判谁错
        beh_ok = (beh_params == src_params)
        mp_ok = (mp_params == src_params)
        verdicts.append({
            'model': m,
            'src': sorted(src_params),
            'beh': sorted(beh_params),
            'mp': sorted(mp_params),
            'beh_ok': beh_ok,
            'mp_ok': mp_ok,
            'beh_extra': sorted(beh_params - src_params),
            'beh_miss': sorted(src_params - beh_params),
            'mp_extra': sorted(mp_params - src_params),
            'mp_miss': sorted(src_params - mp_params),
        })

    print('=== 有差异的模型：以真源为准 ===')
    print('%-22s %-4s %-4s %-6s %-6s %s'
          % ('model', 'src', 'beh', 'mp', 'beh对', 'mp对'))
    print('-' * 78)
    beh_win = mp_win = neither = 0
    for v in verdicts:
        print('%-22s %-4d %-4d %-6d %-6s %s'
              % (v['model'], len(v['src']), len(v['beh']), len(v['mp']),
                 '✅' if v['beh_ok'] else '❌', '✅' if v['mp_ok'] else '❌'))
        if v['beh_ok'] and not v['mp_ok']:
            beh_win += 1
        elif v['mp_ok'] and not v['beh_ok']:
            mp_win += 1
        else:
            neither += 1
        if v['mp_extra']:
            print('    map 多出（真源没有）: %s' % v['mp_extra'][:6])
        if v['beh_miss']:
            print('    behavior 缺（真源有）: %s' % v['beh_miss'][:6])
        if v['beh_extra']:
            print('    behavior 多（真源没有）: %s' % v['beh_extra'][:6])

    print()
    print('=' * 78)
    print('behavior 完全对: %d' % beh_win)
    print('map 完全对:      %d' % mp_win)
    print('两边都不对:      %d' % neither)
    print()
    if mp_win == 0:
        print('✅ 结论：所有差异都是 behavior 对、map 错 ⇒ 切换安全')
    else:
        print('⚠️ 结论：有 %d 个模型 map 对而 behavior 错 ⇒ 切换前需修生成器' % mp_win)


if __name__ == '__main__':
    main()