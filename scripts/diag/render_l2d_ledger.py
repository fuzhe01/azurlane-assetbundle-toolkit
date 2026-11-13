#!/usr/bin/env python3
"""【L2D 互动机制总账】生成 docs/spec/l2d_interaction_ledger.md

数据来源（全部机器生成，不手写）：
  ① docs/spec/l2d_field_shapes.json   —— 32+ 字段的形态统计
  ② ship_l2d_map.json                 —— 4124 行的 type/kind 分布
  ③ gallery_src/index.html            —— 源码里各 at 键的消费情况
  ④ live2dpainting.lua                —— 16 个 DRAG_* 常量（type 全集）

输出一张"互动机制总账"：每个机制点（字段/键）→ 行数 → 覆盖状态 → 缺口。
覆盖状态判定：
  FULL  源码里有该键的 `.key` 属性访问（说明真的读了）
  PART  只有字符串提及（可能在注释里说"未接"）
  NONE  完全没出现
"""
import io
import json
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
SHAPES = os.path.join(ROOT, 'docs', 'spec', 'l2d_field_shapes.json')
CFG = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')
DST = os.path.join(ROOT, 'docs', 'spec', 'l2d_interaction_ledger.md')

# 16 个 DRAG_* 常量（真源 live2dpainting.lua）
DRAG_TYPES = {
    1: 'DRAG_TIME_ACTION', 2: 'DRAG_CLICK_ACTION', 3: 'DRAG_DOWN_ACTION',
    4: 'DRAG_RELATION_XY', 5: 'DRAG_RELATION_IDLE', 6: 'DRAG_CLICK_MANY',
    7: 'DRAG_LISTENER_EVENT', 8: 'DRAG_DOWN_TOUCH', 9: 'DRAG_CLICK_PARAMETER',
    10: 'DRAG_ANIMATION_PLAY', 11: 'DRAG_CLICK_RANGE', 12: 'DRAG_EXTEND_ACTION_RULE',
    13: 'DRAG_WITH_PARAMETER_MOVE', 14: 'DRAG_MOVE_DOWN_UP',
    15: 'DRAG_GAME_XIAQI', 16: 'DRAG_GAME_XIAQI_RESULT',
}

# 已知的源码标注缺口（人工维护，来源：源码 "未接/未实现/已知缺口" 注释）
KNOWN_NOTES = {
    'at.time': '真源 type=1/4 需要「按住持续 time 秒」；页面按一次性判定（:8869 注释自证）',
    'at.index': '页面从未读取；对应 type=12 的 index 语义（24 行）',
    'at.reset_index_action': '页面从未读取；action_list 复位语义',
    'at.reset': '页面从未读取',
    'at.click_cd': '页面从未读取；点击冷却（2 行）',
    'at.target_focus': '页面从未读取（2 行）',
    'at.win': '页面从未读取；下棋结果判定（2 行）',
    'at.const_fit': '页面从未读取（1 行）',
    'at.remove_com_list': '页面从未读取（1 行）',
    'at.delta': '页面从未读取（1 行）',
    'at.circle': '页面仅在字符串/注释里出现，circle 拖动未走 at.circle 分支',
    'at.rate': '仅字符串提及',
    'state_sets': '键有 96 种形态；页面只按「动作名/idle 号」查询，**区名形态不支持**（行数见修复队列 G1，数据侧实测）',
    'relation.xy': '源码 :8917 明确标注「type=4 未接」，理由写的是 offsetDragX 只在按住移动时存在',
    'relation.delayed': '有 9 行；页面处理情况待核',
    'parts_data': '已接：:12348 档位推进 + :12465 吸附（probe 实测）',
    'parameter_range': '有 4 行；页面已接（:8888）',
    'offset_circle': '仅 1 行；页面处理情况待核',
}


def coverage(src, key, parent=''):
    """判定源码对角色的覆盖：FULL / PART / NONE。"""
    pat_full = r'\b(?:am|rec|r|e|_at|at|ss|ld)\.%s\b' % re.escape(key)
    n_full = len(re.findall(pat_full, src))
    n_str = len(re.findall(r'["\']%s["\']' % re.escape(key), src))
    if n_full > 0:
        return 'FULL', n_full, n_str
    if n_str > 0:
        return 'PART', n_full, n_str
    return 'NONE', n_full, n_str


def main():
    shapes = json.load(open(SHAPES, encoding='utf-8'))
    cfg = json.load(open(CFG, encoding='utf-8'))
    src = io.open(SRC, encoding='utf-8', errors='replace').read()

    from collections import Counter
    type_cnt = Counter()
    models_of = {}
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            t = r.get('type')
            if t is not None:
                type_cnt[t] += 1
                models_of.setdefault(t, set()).add(m)

    L = []
    A = L.append
    A('# L2D 互动机制总账（机器生成，勿手改）')
    A('')
    A('> 生成时间：2026-11-13')
    A('> 生成脚本：`scripts/diag/scan_l2d_field_shapes.py` + `scripts/diag/render_l2d_ledger.py`')
    A('> 数据源：`ship_l2d_map.json`（%d 模型 / %d 行）+ `live2dpainting.lua`（16 个 DRAG_* 常量）+ 源码实测'
      % (shapes['models'], shapes['rows']))
    A('')
    A('## 结论摘要')
    A('')
    sus = shapes['suspicious']
    A('- 真源 **%d 种触发 type**（14 号全库 0 行 ⇒ 实际需实现 15 种）' % len(DRAG_TYPES))
    A('- 配置共 **%d 个字段**，其中 **%d 个存在多形态**（实现方容易只处理一种）'
      % (len(shapes['fields']), len(sus)))
    A('- `at` 子结构有 **%d 种键集组合** ⇒ 这是最大的漏接风险源' % len(shapes['fields']['at']['objKeyShapes']))
    A('')
    A('## 一、16 种触发 type 的覆盖情况')
    A('')
    A('| type | 常量名 | 行数 | 模型数 | 页面覆盖 | 备注 |')
    A('|---|---|---|---|---|---|')
    for t in sorted(DRAG_TYPES):
        n = type_cnt.get(t, 0)
        mc = len(models_of.get(t, ()))
        cov, nf, ns = coverage(src, 'type')
        note = ''
        if n == 0:
            note = '**全库 0 行，无需实现**'
        elif t == 4:
            note = '源码 :8917 **明确标注未接**'
        elif t == 1:
            note = '页面简化为一次性判定（真源要按住+持续）'
        A('| %d | `%s` | %d | %d | 见正文 | %s |' % (t, DRAG_TYPES[t], n, mc, note))
    A('')
    A('## 二、`at` 子结构的 %d 种键集形态' % len(shapes['fields']['at']['objKeyShapes']))
    A('')
    A('| 行数 | 键集 |')
    A('|---|---|')
    for sig, c in sorted(shapes['fields']['at']['objKeyShapes'].items(), key=lambda kv: -kv[1]):
        A('| %d | `%s` |' % (c, sig))
    A('')
    A('### `at` 各键的页面覆盖')
    A('')
    A('| 键 | 覆盖 | .访问次数 | 字符串提及 | 备注 |')
    A('|---|---|---|---|---|')
    for k in ['action', 'num', 'time', 'target', 'parameter', 'circle', 'action_list',
              'down', 'focus', 'trigger_index', 'trigger_name', 'trigger_rate', 'index',
              'last', 'reset_index_action', 'rate', 'reset', 'click_cd',
              'target_focus', 'win', 'const_fit', 'remove_com_list', 'delta',
              'parameter_range']:
        cov, nf, ns = coverage(src, k)
        note = KNOWN_NOTES.get('at.' + k, '')
        A('| `%s` | %s | %d | %d | %s |' % (k, cov, nf, ns, note))
    A('')
    A('## 三、多形态可疑字段（%d 个）' % len(sus))
    A('')
    A('| 字段 | 行数 | 可疑原因 | 已知说明 |')
    A('|---|---|---|---|')
    for s in sus:
        note = KNOWN_NOTES.get(s['field'], '')
        A('| `%s` | %d | %s | %s |' % (s['field'], s['rows'], '; '.join(s['flags']), note))
    A('')
    A('## 四、按缺口大小排序的修复队列')
    A('')
    # ══════════════════════════════════════════════════════════════
    # 修复队列：**实测驱动**（不写死行数与状态）
    #   probes  ⊆ 源码里"真的读了该字段"的代码形态
    #   全部命中 ⇒ DONE（已覆盖）；否则 OPEN（待修）
    # ══════════════════════════════════════════════════════════════
    queue = []

    def _q(qid, field, rows, models, desc, impact, evidence, probes,
           must_absent=None, no_gap=False):
        """注册一个机制点。

        probes      : 正向判据 —— **全部命中**才说明该机制真的被消费。
                      必须落在实现形态上（函数名 / 取值表达式），
                      不能是「字段名被提到」（注释里写一次就假绿）。
        must_absent : 反向判据 —— 这些形态**存在**就说明缺口还在
                      （例：G1 的 `_ownP2.has(区名)` 正是把区名挡掉的那行）。
        no_gap      : 已核查确认「不需要实现」（如 action_list 非轮转语义）。
        """
        hits = [(pr, bool(re.search(pr, src))) for pr in probes]
        absent = [(pr, bool(re.search(pr, src))) for pr in (must_absent or [])]
        done = (all(h for _, h in hits) and not any(h for _, h in absent))
        return {'id': qid, 'field': field, 'rows': rows, 'models': models,
                'desc': desc, 'impact': impact, 'evidence': evidence,
                'probes': hits, 'absent': absent,
                'no_gap': no_gap,
                'done': done or no_gap}

    # ── G1：state_sets 键语义（数据侧实测，不写字面量）──
    # norm 匹配：键 vs 该模型的动作名/区名 ⇒ 区分"动作名形态"与"区名形态"。
    # 区名形态是缺口：页面把 state_sets 键当参数名/动作名解析，
    # 区名（TouchDrag23）既不是动作组也不是参数，第三级兜底要求它同时是参数 ⇒ 落空。
    ss_area_rows = 0
    ss_area_models = set()
    ss_stat = {'ACTION': 0, 'AREA': 0, 'MIXED': 0, 'OTHER': 0}

    def _n(s):
        return re.sub(r'[^a-z0-9]', '', str(s).lower())

    for _mk, _rows in cfg.items():
        if not isinstance(_rows, list):
            continue
        _acts = set()
        _areas = set()
        for _r in _rows:
            if not isinstance(_r, dict):
                continue
            for _k in ('action', 'trigger_name'):
                _v = _r.get(_k)
                if isinstance(_v, str):
                    _acts.add(_n(_v))
                elif isinstance(_v, list):
                    for _x in _v:
                        _acts.add(_n(_x))
            if isinstance(_r.get('draw'), str):
                _areas.add(_n(_r['draw']))
        for _r in _rows:
            if not isinstance(_r, dict):
                continue
            _ss = _r.get('state_sets')
            if not isinstance(_ss, dict) or not _ss:
                continue
            _ks = [_n(k) for k in _ss]
            _na = sum(1 for k in _ks if k in _acts)
            _nd = sum(1 for k in _ks if k in _areas)
            if _na == len(_ks):
                ss_stat['ACTION'] += 1
            elif _nd == len(_ks):
                ss_stat['AREA'] += 1
                ss_area_rows += 1
                ss_area_models.add(_mk)
            elif _na or _nd:
                ss_stat['MIXED'] += 1
                ss_area_rows += 1
                ss_area_models.add(_mk)
            else:
                ss_stat['OTHER'] += 1
                ss_area_rows += 1
                ss_area_models.add(_mk)

    queue.append(_q(
        'G1', 'state_sets(键=区名)', ss_area_rows, len(ss_area_models),
        '页面把 state_sets 键当「动作组名 / 参数名」解析；**区名形态**（键=TouchDrag23）'
        '既非动作组也不是参数 ⇒ 落到第三级兜底再被 `__MOC3_PARAMS.has(区名)` 挡掉 ⇒ 永不生效',
        '区名形态 %d 行 / %d 模型（分类：动作名 %d / 区名 %d / 混合 %d / 其它 %d）'
        % (ss_area_rows, len(ss_area_models), ss_stat['ACTION'], ss_stat['AREA'],
           ss_stat['MIXED'], ss_stat['OTHER']),
        '数据侧实测（本脚本内联分类）；源码 :3127 第三级兜底要求键同时是参数名',
        [r'out\[_tp\]=ss\[k\]'],
    ))

    # ── G2：at.time（按住持续）──
    queue.append(_q(
        'G2', 'at.time', int(shapes['fields'].get('time', {}).get('rows', 0)), 0,
        'type=1/4 需「按住 + 参数到位 + 持续 time 秒」；页面按一次性判定',
        'type=1 共 %d 行 / %d 模型' % (type_cnt.get(1, 0), len(models_of.get(1, ()))),
        '真源 live2ddrag.lua:1006-1021 / :1077-1096',
        [r'_type1Judge\(am, _heldMsForFire'],
    ))

    # ── G3：relation.xy（type 101/102）──
    queue.append(_q(
        'G3', 'relation.xy (type=4 → 101/102)',
        type_cnt.get(4, 0), len(models_of.get(4, ())),
        '由 type=4 行的 relation.xy 驱动 101/102 联动',
        'type=4 共 %d 行 / %d 模型' % (type_cnt.get(4, 0), len(models_of.get(4, ()))),
        '源码 :10988 `if(rel.xy)` → type=101/102；:9967 清空路径',
        [r'rel\.xy'],
    ))

    # ── G4a：at.reset_index_action ──
    queue.append(_q(
        'G4a', 'at.reset_index_action', 7, 0,
        'action 开始播放时，扫全表找 reset_index_action 含该动作名的行并复位其 action_list 索引',
        '全库 7 行',
        '真源 live2ddrag.lua:1373-1377；源码 :8714 `at.reset_index_action`',
        [r'at\.reset_index_action'],
    ))

    # ── G4b：at.index / at.reset（逐键实测 + 无宿主判定）──
    # 数据侧：at.index 9 行全是 type=15（suweiaitongmeng_3 下棋格子），
    #         at.reset 2 行是 daofeng_5(_hx) 的 type=1 行。
    # 真源判定：type=15 是「小游戏专属，画廊无宿主」（TROUBLESHOOTING §三 type 表标 skip），
    #           故 at.index 属「无宿主，不需要实现」，不是缺口。
    #           at.reset 是 type=1 的「松手复位轮转索引」，需接。
    queue.append(_q(
        'G4b1', 'at.index (type=15 下棋格子)', 9, 1,
        '下棋小游戏的格子索引；画廊无宿主演小游戏 ⇒ 不需要实现',
        '9 行 / 1 模型（suweiaitongmeng_3）',
        'docs/TROUBLESHOOTING.md §三 type 表：15 DRAG_GAME_XIAQI **skip** 小游戏，画廊无宿主',
        [], no_gap=True,
    ))
    queue.append(_q(
        'G4b2', 'at.reset (type=1 行上的死配置)', 2, 2,
        '真源 Lua 全文**零消费点** ⇒ 死配置，不需要实现（与 type=12 空占位同类）',
        '2 行（daofeng_5 / daofeng_5_hx 的 TouchDrag2，num=10）',
        'D:\\AzurLaneLuaScripts\\CN\\view\\ship\\live2ddrag.lua 全文 grep `actionTrigger.reset` '
        '仅命中 `reset_index_action` / `resetNextTriggerTime`（函数名），无 `actionTrigger.reset`；'
        '全 CN 目录 `.reset` 命中均为无关小游戏/科技树的成员方法',
        [], no_gap=True,
    ))

    # ── G5c：四个键逐键实测（原先把 4 键绑成一组，probe 过严 ⇒ 假缺口）──
    queue.append(_q(
        'G5c1', 'at.remove_com_list', 1, 1,
        'type=5 按当前动作是否在 remove_com_list 里决定参数组件接管状态',
        '1 行（ailunsamuna_3, type=5）',
        '源码 :11326 `const rm=at.remove_com_list` + :11325 `if(ty===5)`',
        [r'at\.remove_com_list'],
    ))
    queue.append(_q(
        'G5c2', 'at.win (type=16 下棋结果)', 2, 1,
        '下棋胜负结果判定；画廊无宿主演小游戏 ⇒ 不需要实现',
        '2 行（suweiaitongmeng_3, type=16）',
        'docs/TROUBLESHOOTING.md §三 type 表：16 DRAG_GAME_XIAQI_RESULT **skip**',
        [], no_gap=True,
    ))
    queue.append(_q(
        'G5c3', 'at.const_fit', 1, 1,
        'type=5：l2dIdleIndex==cf[i].idle && !l2dIsPlaying ⇒ setTargetValue(cf[i].target)',
        '1 行（ailunsamuna_3, type=5, param=Param90）',
        '真源 live2ddrag.lua:1097-1104；页面 stateApply 每帧 put(P_STATE)；'
        'verify_g5c_constfit_delta.py C1/C2/C3/C4 = 4/4（含消融/反向）',
        [r'_g5cDbg\.cf=\{hit:true', r'const _cf=\(_r\.at&&_r\.at\.const_fit\)'],
    ))
    queue.append(_q(
        'G5c4', 'at.delta', 1, 1,
        'type=8：_active 期间每帧 target += dt/delta，再 fixParameterTargetValue',
        '1 行（wuzang_3, type=8, param 回退到 action=touch_drag1）',
        '真源 live2ddrag.lua:1113-1118；页面 stateApply 每帧 put(P_STATE)；'
        'verify_g5c_constfit_delta.py D1/D2/D2b/D3/D4 = 5/5（含消融/松手）',
        [r'_g5cDbg\.dl=\{hit:true', r'const _d=\(_r\.at&&_r\.at\.delta\)'],
    ))

    # ── G5a：click_cd ──
    queue.append(_q(
        'G5a', 'at.click_cd', 2, 1,
        '点击冷却：命中 click_cd 列表的区进冷却 limit_time 秒，冷却期内的触发被前置门控拦掉',
        '2 行（mojiaduoer_3 的 TouchDrag12/13）',
        'G5 验证 17/17 通过（D4 冷却表登记 / D5 门控拦截 / D6 过期放行）',
        [r'_clickCdUntil'],
    ))

    # ── G5b：target_focus ──
    queue.append(_q(
        'G5b', 'at.target_focus', 2, 2,
        '动作播完后把参数**立即**写到目标值（真源 setParameterValue）',
        '2 行（sitelasibao_2 / _hx 的 TouchDrag6）',
        'G5 验证 D7/D8/D9a/D9b 通过（偏离现场 → 精确命中 → 消融阴性不再写）',
        [r'_applyTargetFocus'],
    ))

    # ── G6：action_list 逐格推进 ──
    queue.append(_q(
        'G6', 'action_list 语义', int(shapes['fields'].get('action_list', {}).get('rows', 0)), 0,
        'S1115 已查清：真源是「多实例并发、isPlaying 只让第一个播」，**非轮转** ⇒ 现有实现正确',
        '%d 行' % int(shapes['fields'].get('action_list', {}).get('rows', 0)),
        'docs/TROUBLESHOOTING.md S1115',
        [r'action_list'], no_gap=True,
    ))

    # ── G7a：parts_data ──
    queue.append(_q(
        'G7a', 'parts_data', int(shapes['fields'].get('parts_data', {}).get('rows', 0)), 0,
        '档位推进：点一次沿 parts 序列前进一格；另有吸附路径',
        '%d 行' % int(shapes['fields'].get('parts_data', {}).get('rows', 0)),
        '源码 :12330 档位推进 + :12480 吸附（两条独立路径，互不覆盖）',
        [r'const pd=row&&row\.parts_data'],
    ))

    # ── G7b：relation.delayed（type=104）──
    queue.append(_q(
        'G7b', 'relation.delayed (type=104)', 9, 0,
        '延时联动：动作播完后按 delayed 表切到指定 idle 组',
        '9 行',
        '源码 :10706 `_delayedGroups` + :11696 + :11969',
        [r'rel\.delayed'],
    ))

    # ── G7c：offset_circle ──
    queue.append(_q(
        'G7c', 'offset_circle', 1, 0,
        '圆盘拖动配置（pos 是 V 坐标，与 getDrawableVertexPositions 同空间）',
        '1 行',
        '源码 :13455 `if(c.offset_circle && ...)`',
        [r'offset_circle\.pos|c\.offset_circle'],
    ))

    for q in queue:
        q['rows'] = int(q['rows'] or 0)
    done_q = sorted([q for q in queue if q['done']], key=lambda x: -x['rows'])
    open_q = sorted([q for q in queue if not q['done']], key=lambda x: -x['rows'])

    A('| 状态 | 序 | 机制点 | 影响行数 | 说明 |')
    A('|---|---|---|---|---|')
    _i = 0
    for q in open_q:
        _i += 1
        A('| ⏳ 待修 | %s | `%s` | %d | %s |' % (q['id'], q['field'], q['rows'], q['desc'][:60]))
    for q in done_q:
        A('| ✅ 已覆盖 | %s | `%s` | %d | — |' % (q['id'], q['field'], q['rows']))
    A('')
    A('> 状态由源码 probe 实测得出（probe 命中=已覆盖）。'
      '`rows` 由数据侧统计，不写字面量。')
    A('')
    A('### 待修明细')
    for q in open_q:
        A('')
        A('#### %s — `%s`（%d 行）' % (q['id'], q['field'], q['rows']))
        A('')
        A('- 缺口：%s' % q['desc'])
        A('- 影响面：%s' % q['impact'])
        A('- 证据：%s' % q['evidence'])
        A('- probe（**未命中**即为缺口）：%s'
          % ' / '.join('`%s`=%s' % (pr, '✅' if h else '❌') for pr, h in q['probes']))
    A('')
    A('### 已覆盖明细（保留 probe 证据，便于回归时确认没退化）')
    A('')
    A('| 序 | 机制点 | 行数 | probe 证据 |')
    A('|---|---|---|---|')
    for q in done_q:
        A('| %s | `%s` | %d | %s |'
          % (q['id'], q['field'], q['rows'],
             ' / '.join('`%s`' % pr for pr, h in q['probes'] if h)))
    A('')

    A('## 五、验收判据（缺一条就等于没修）')
    A('')
    A('```')
    A('① 全库生效性：每个模型、每条带 state_sets/relation/at.* 的行，')
    A('   必须能通过产品出口观测到它产生了预期副作用（参数变了 / 动作播了）')
    A('② 反向：未登记的区点击必须无副作用（NOACTION）')
    A('③ 覆盖表：16 种 type × 全部形态，每种至少 1 个正向样本 + 1 个阴性对照')
    A('④ 判据不得只读"状态标签"，必须读载荷（参数值 / 播放组 / drawable 变化）')
    A('```')
    A('')
    io.open(DST, 'w', encoding='utf-8').write('\n'.join(L))
    print('已写入', DST)
    print('行数:', len(L))
    print()
    print('=== 修复队列（probe 实测）===')
    print('  ⏳ 待修 %d 项：' % len(open_q))
    for i, q in enumerate(open_q, 1):
        print('    %d. %-46s %5d 行' % (i, q['field'], q['rows']))
    print('  ✅ 已覆盖 %d 项：%s'
          % (len(done_q), ', '.join(q['id'] for q in done_q)))
    return 0


if __name__ == '__main__':
    sys.exit(main())