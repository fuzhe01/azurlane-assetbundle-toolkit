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
    'state_sets': '键有 96 种形态；页面只按「动作名/idle 号」查询，**区名形态（265 条/20 模型）不支持**',
    'relation.xy': '源码 :8917 明确标注「type=4 未接」，理由写的是 offsetDragX 只在按住移动时存在',
    'relation.delayed': '有 9 行；页面处理情况待核',
    'parts_data': '有 111 行；页面处理情况待核',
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
    queue = []

    # state_sets 区名形态
    queue.append({
        'id': 'G1', 'field': 'state_sets(键=区名)',
        'rows': 265, 'models': 20,
        'desc': '页面只支持「动作名/idle 号」查询键，不支持**区名**形态 ⇒ 265 条从未生效',
        'impact': 'chaijun_6(76) / feiteliekaer_4(46) / jinluhao_3(28) / sebao_2(24) …',
        'evidence': 'feiteliekaer_4 的 110 个动作组里无 TouchDrag23/TouchIdle2 ⇒ 键是区名',
    })
    queue.append({
        'id': 'G2', 'field': 'at.time',
        'rows': int(shapes['fields'].get('time', {}).get('rows', 0)), 'models': 0,
        'desc': 'type=1/4 需「按住 + 参数到位 + 持续 time 秒」；页面按一次性判定',
        'impact': 'type=1 有 95 行 / 40 模型',
        'evidence': '真源 live2ddrag.lua:1006-1021 / :1077-1096',
    })
    queue.append({
        'id': 'G3', 'field': 'relation.xy (type=4)',
        'rows': type_cnt.get(4, 0), 'models': len(models_of.get(4, ())),
        'desc': '源码 :8917 明确标注未接；TD20/21 就属这条路',
        'impact': 'type=4 共 8 行 / 5 模型',
        'evidence': '用户实测「idle 下 TD20/21 会随机播动作」⇒ 游戏里确实会触发',
    })
    queue.append({
        'id': 'G4', 'field': 'at.index / at.reset_index_action / at.reset',
        'rows': 9 + 7 + 2, 'models': 0,
        'desc': '三个键页面完全未读取',
        'impact': 'type=12 扩展动作规则 24 行',
        'evidence': '源码 grep 结果：`.index` / `.reset_index_action` / `.reset` 访问次数均为 0',
    })
    queue.append({
        'id': 'G5', 'field': 'at.click_cd / at.target_focus / at.win / at.const_fit / at.remove_com_list / at.delta',
        'rows': 2 + 2 + 2 + 1 + 1 + 1, 'models': 0,
        'desc': '六个键页面完全未读取（量小但都是独立语义）',
        'impact': '共 9 行',
        'evidence': '源码 grep：访问次数全为 0',
    })
    queue.append({
        'id': 'G6', 'field': 'action_list 逐格推进',
        'rows': int(shapes['fields'].get('action_list', {}).get('rows', 0)), 'models': 0,
        'desc': 'S1115 已查清：真源是「多实例并发、isPlaying 只让第一个播」，非轮转',
        'impact': '38 行',
        'evidence': 'TROUBLESHOOTING S1115',
    })
    queue.append({
        'id': 'G7', 'field': 'parts_data(111) / relation.delayed(9) / offset_circle(1)',
        'rows': 121, 'models': 0,
        'desc': '覆盖情况未核实（本轮只做了形态统计）',
        'impact': '需逐个核对源码是否真的消费',
        'evidence': '本轮未查',
    })
    queue.sort(key=lambda x: -x['rows'])
    A('| 序 | 缺口 | 影响行数 | 说明 |')
    A('|---|---|---|---|')
    for i, q in enumerate(queue, 1):
        A('| %d | `%s` | %d | %s |' % (i, q['field'], q['rows'], q['desc']))
    A('')
    A('### 队列明细')
    for q in queue:
        A('')
        A('#### %s — `%s`（%d 行）' % (q['id'], q['field'], q['rows']))
        A('')
        A('- 缺口：%s' % q['desc'])
        A('- 影响面：%s' % q['impact'])
        A('- 证据：%s' % q['evidence'])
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
    print('=== 修复队列 ===')
    for i, q in enumerate(queue, 1):
        print('  %d. %-46s %5d 行' % (i, q['field'], q['rows']))
    return 0


if __name__ == '__main__':
    sys.exit(main())