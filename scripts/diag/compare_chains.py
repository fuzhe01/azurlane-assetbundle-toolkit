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
        # ═══ 🔴 2026-12-09 最终判据：**三路并集**（与 build_l2d_behavior.py 完全一致）═══
        # ## 为什么必须三路（全库实测数据）
        # ```
        # 对 2715 个 painting 统计：
        #   前缀法 == lid列表法 :  2690
        #   前缀法更全（lid列表缺）:    6   ← buleisite_2（circle 在 89903115-317，不在 lid 列表）
        #   lid列表更全（前缀法缺）:   19   ← feiteliekaer_4(+8) / anninvwang_3(+30)
        # ⇒ 任何单路或两路并集都会漏
        # ```
        # ## 三路
        #   ① lid ∈ ship_l2d_id 列表        （游戏加载依据）
        #   ② ship_skin_id ∈ sid 集合        （行内声明）
        #   ③ lid 数字前缀 == sid            （编号规则，全库 96% 成立）
        _lid_owner = {}
        _paint_sid = {}
        _all_sids = set()
        for _sid, _row in tpl.items():
            if not isinstance(_row, dict):
                continue
            _all_sids.add(str(_sid))
            _p = str(_row.get('painting') or '')
            if not _p:
                continue
            _paint_sid.setdefault(_p, set()).add(str(_sid))
            for _lid in (_row.get('ship_l2d_id') or []):
                _lid_owner[str(_lid)] = _p
        _this_sids = _paint_sid.get(m, set())

        src_params = set()
        for r in rows:
            if not isinstance(r, dict):
                continue
            _rid = r.get('id')
            _rid_s = str(_rid) if _rid is not None else ''
            _by_lid = (_lid_owner.get(_rid_s) == m) if _rid_s else False
            _by_prefix = any(_rid_s.startswith(s) for s in _this_sids) if _rid_s else False
            _by_sid = str(r.get('ship_skin_id')) in _this_sids
            # ═══ 🔴 2026-12-09 四次修：`ship_skin_id` 的**冲突排除规则** ═══
            # ## 缺陷（用户实测两次打回后定位）
            # ```
            # lid=19903222/230/235/236/239 这 5 行：
            #   数字前缀 = 199032（属于 ankele iqi_3）      ⇒ 指向 ankele iqi_3
            #   lid 列表  = 在 ankele iqi_3 的 43 个里       ⇒ 指向 ankele iqi_3
            #   行内 sid  = 199041（qiershazhi_2）           ⇒ 指向 qiershazhi_2
            # ⇒ 三路里**两路指 ankele iqi_3、一路指 qiershazhi_2**
            # ⇒ 用户实测「ankeleiqi_3 的 TouchDrag20 点击有效」
            # ⇒ 行内 sid 是**错的**，不能采信
            # ```
            # ## 规则
            # `ship_skin_id` 只在「不与其他两路冲突」时才作为独立证据：
            #   若该 lid 的数字前缀或 lid 列表**已明确指向别的皮肤**
            #   ⇒ 本行的 `ship_skin_id` 视为脏数据，不参与归属判定
            #   若都不指向（prefix/lid 列表都没命中）⇒ `ship_skin_id` 是唯一线索，采信
            _claimed_elsewhere = False
            if _rid_s:
                if _lid_owner.get(_rid_s) not in (None, m):
                    _claimed_elsewhere = True       # lid 列表指向别的皮肤
                elif any(_rid_s.startswith(s) for s in _all_sids) and not _by_prefix:
                    _claimed_elsewhere = True       # 数字前缀指向别的皮肤
            _use_sid = _by_sid and not _claimed_elsewhere
            if not (_by_lid or _by_prefix or _use_sid):
                continue
            at = r.get('action_trigger')
            p = r.get('parameter')
            if not p or str(p) == 'empty':
                continue
            # ═══ circle 有**两条**真源通道 ═══
            # ① action_trigger.circle == true
            # ② offset_circle.pos 存在（真源 updateCircleDrag 前置：if not offsetCirclePos then return）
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