#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""l2d_health_check.py — Live2D 全库体检（离线，不启浏览器）。

## 为什么需要
2026-12-04 一轮里连续踩了四个坑（分屏线拖不动 ×3 层 + 动作不播），全部靠
"用户报一个、我查一个" 发现。根因是**没有一道全量体检**，改动后只能靠人工点。

本脚本把那一轮用到的诊断固化下来，一次跑完 264 个模型，产出「问题模型清单」。

## 七道检查

### A. 配置行对齐（真源 ↔ ship_l2d_map）
判据：真源 `ship_l2d.json` 里属于本皮肤的每一行，`ship_l2d_map` 都要有同 id。
能抓：ID 错位、整行丢失（表现为"点了没反应"）。

### B. 动作可达性
判据：磁盘上的每个 motion3，必须能从至少一个入口触发：
  ① 某行 `action_trigger.action` 直接指向它
  ② 它在 `idle_groups` 里（待机组）
  ③ 它在 `chain` 里（动作链回落目标）
能抓：「动作存在但点不到」。

### C. 参数量程完整性
判据：moc3 里的每个参数都要有 `{min,max,default}`，且 `min<=default<=max`。
能抓：`moc3_param_ranges.json` 缺模型 / 解析错位。

### D. 曲线 Target 排序
判据：每个 motion3 的 `Curves[].Target` 必须按 Model→Parameter→PartOpacity 单调。
能抓：内核求值遇切换即停 ⇒ 切换点之后的曲线全部失效（§35）。

### E. 实时拖拽参数不得进 carry
判据：`ship_l2d_map` 里 `kind=='drag'` 的参数，不得出现在 `clip_state_carry[*].carry`。
能抓：pin 每帧重申压死拖动（§641，分屏线拖不动第三层）。

### F. 分屏线标定可达性
判据：对有 `kind=='drag'` 且 `parts_data` 的参数，其 motion3 曲线两端必须
      能驱动某个 drawable（否则 splitCalib 的 la===lb ⇒ 拖动恒 null，§639）。
能抓：遮罩件选错 / 边界选错。

### G. 门控数据自洽
判据：`gated_params` 里的每个参数，必须满足
      ① 在 moc3 参数表里（否则永远取不到值）
      ② 不在每帧动画参数排除表里（否则眨一次眼就锁死）
能抓：§637 那个「照搬 SIREN 会锁死待机」的坑复发。

## 用法
    py -3 scripts/diag/l2d_health_check.py                # 全库
    py -3 scripts/diag/l2d_health_check.py --model ougen_8
    py -3 scripts/diag/l2d_health_check.py --json .diag/l2d_health.json
    py -3 scripts/diag/l2d_health_check.py --fail-on warn   # CI 用

退出码：0 = 全绿或仅有 info；1 = 有 error（或 warn，当 --fail-on warn）。
"""
import argparse
import glob
import io
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths as P  # noqa: E402

SKIN_TPL = {}
ANIM_STATE = {}
TARGET_ORDER = {'Model': 0, 'Parameter': 1, 'PartOpacity': 2}

# 每帧动画参数（与 build_clip_state_carry.py 的 GATE_EXCLUDE 同源）
GATE_NEVER = {
    'ParamEyeLOpen', 'ParamEyeROpen', 'ParamEyeBallX', 'ParamEyeBallY',
    'ParamAngleX', 'ParamAngleY', 'ParamAngleZ', 'ParamMouthOpenY',
    'ParamMouthForm', 'ParamBreath', 'ParamBodyAngleX', 'ParamBodyAngleY',
    'ParamBodyAngleZ', 'ParamHairFront', 'ParamHairBack', 'ParamHairSide',
    'ParamEyeLSmile', 'ParamEyeRSmile',
}


# ════════════════════ 数据加载 ════════════════════

def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    try:
        return json.load(io.open(path, encoding='utf-8'))
    except Exception:
        return default


def motion_curves_segments_only(path):
    """只读 Curves[].{Target,Id,Segments}，避免整文件深拷贝"""
    try:
        d = json.load(io.open(path, encoding='utf-8'))
    except Exception:
        return None
    return d.get('Curves') or []


def seg_values(segs):
    """从 Segments 提取采样值（起点 + 各段终点）"""
    if not segs or len(segs) < 3:
        return []
    out = []
    v0 = segs[1]
    if isinstance(v0, (int, float)):
        out.append(float(v0))
    i = 2
    while i < len(segs):
        op = segs[i]
        if op == 1:
            if i + 6 >= len(segs):
                break
            v = segs[i + 6]
            if isinstance(v, (int, float)):
                out.append(float(v))
            i += 7
        elif op in (0, 2, 3):
            if i + 2 >= len(segs):
                break
            v = segs[i + 2]
            if isinstance(v, (int, float)):
                out.append(float(v))
            i += 3
        else:
            break
    return out


# ════════════════════ 检查项 ════════════════════

class Issue:
    __slots__ = ('model', 'check', 'level', 'msg')

    def __init__(self, model, check, level, msg):
        self.model = model
        self.check = check
        self.level = level
        self.msg = msg

    def as_dict(self):
        return {'model': self.model, 'check': self.check,
                'level': self.level, 'msg': self.msg}


def check_A_config_align(model, ctx):
    """A. 配置行对齐：真源 ↔ ship_l2d_map"""
    out = []
    src = ctx['src_l2d'] or {}
    rows = ctx['map_rows'] or []
    # 🔴 2026-12-04：判据必须用 **ship_l2d_id**，不能用 ship_skin_id
    # 实测反例 telafaerjia_2 / shi_2：两者真源 ship_skin_id 都是 101170（48 行），
    # 但皮肤表给的 ship_l2d_id 分别是 20138101~113(13) 和 20515101~133(33)，
    # 剩 2 行（20138114/115，draw 为空）谁都没有。
    # 按 skin_id 分组会误判「telafaerjia_2 缺 35 行」，实际它一行不缺。
    our_ids = set(str(r.get('id')) for r in rows if r.get('id') is not None)
    if not our_ids:
        # 🔴 2026-12-04：「无任何行」要先分清 **该不该有**。
        # 全库 120 个无配置模型实测：
        #   96 个在皮肤表里有 painting 行但 ship_l2d_id 全空
        #   24 个皮肤表里连 painting 行都没有
        #   ⇒ 零个有 lid 数据 ⇒ **真源本来就没有交互配置**，不是我们丢了。
        # 它们 model3.json 的 HitAreas 恒为 3（只有 TouchHead/Body/Special），
        # 游戏里也只能点这三处 ⇒ 判 info 不判 error。
        return [Issue(model, 'A', 'info',
                      '无交互配置（真源 ship_l2d_id 为空，属正常）')]
    # 本模型的 lid 清单：从皮肤表 painting → ship_l2d_id（权威）
    src_ids = set()
    skin_rows = ctx.get('skin_tpl') or {}
    lids = None
    for _sid, _row in skin_rows.items():
        if not isinstance(_row, dict):
            continue
        if (_row.get('painting') or '') != model:
            continue
        lids = [str(x) for x in (_row.get('ship_l2d_id') or [])]
        break
    # 🔴 _hx（换色版）在皮肤表里**没有自己的 painting 行**，复用母版的 lid。
    # 实测 xinnong_3_hx：皮肤表查不到 ⇒ 兜底按 skin_id 反而更严 ⇒ 误报「缺 3 行」。
    # aijier_3_hx 同理但恰好全给，所以只有 xinnong_3_hx 露头。
    if lids is None and model.endswith('_hx'):
        _base = model[:-3]
        for _sid, _row in skin_rows.items():
            if not isinstance(_row, dict):
                continue
            if (_row.get('painting') or '') != _base:
                continue
            lids = [str(x) for x in (_row.get('ship_l2d_id') or [])]
            break
    if lids is not None:
        src_ids = {x for x in lids if x in src}
    if not src_ids:
        # 兜底：皮肤表查不到 → 退回按 skin_id（会偏保守，但不会漏真缺）
        skin = None
        for r in rows:
            v = src.get(str(r.get('id') or ''))
            if isinstance(v, dict) and v.get('ship_skin_id'):
                skin = v['ship_skin_id']
                break
        if skin is None:
            return [Issue(model, 'A', 'warn', '无法反推本模型 lid（皮肤表与真源都查不到）')]
        src_ids = set(k for k, v in src.items()
                      if isinstance(v, dict) and v.get('ship_skin_id') == skin)
    miss = src_ids - our_ids
    if miss:
        # 🔴 2026-12-04：_hx 画法变体**只继承它自己 moc3 里真实存在的区**
        # build_ship_l2d_map.py L913 用「draw 名是否出现在 moc3 字节里」判存在性。
        # 实测判据准确：xinnong_3_hx 的 moc3 只有 TouchDrag1/5，
        # 母版的 TouchDrag2/3/4 确实不在它模型里 ⇒ 跳过 3 行是**正确行为**
        # （盲拷会挂到不存在的区上，历史上「33 行挂错模型」就是这个形态）。
        # ⇒ _hx 缺行判 info；普通模型缺行才判 error。
        _lvl = 'info' if model.endswith('_hx') else 'error'
        out.append(Issue(model, 'A', _lvl,
                         '%d 行未继承（真源有，但本模型 moc3 里无对应区）: %s'
                         % (len(miss), sorted(miss)[:5]) if _lvl == 'info'
                         else '缺 %d 行（真源有）: %s' % (len(miss), sorted(miss)[:5])))
    extra = our_ids - src_ids
    if extra:
        out.append(Issue(model, 'A', 'warn',
                         'ship_l2d_map 多 %d 行（真源无）: %s'
                         % (len(extra), sorted(extra)[:5])))
    return out


# ═══════════════════════════════════════════════════════════════════
# 真源核验：读 bundle 的 AnimatorController，判 state 是否真的挂着动作
# ═══════════════════════════════════════════════════════════════════
_ANIM_CACHE = {}


def _probe_animator_states(model, state_names):
    """对每个 state 名，返回 'has_tree' / 'empty' / 'unknown'。

    ## 为什么需要这一步（2026-12-05，§644 的教训）
    「动作磁盘缺失」有两种成因，处置完全相反：
      · 我方提取漏了      ⇒ 真缺陷，必须补
      · 游戏侧 state 是空的 ⇒ 游戏同样不播，与游戏一致，不用补
    只看「我们磁盘上有没有这个 motion3」**无法区分**这两者，
    必须去真源（bundle 的 AnimatorController）看该 state 的 BlendTree。

    ## 判据（实测校准）
    ```
    feiteliedadi_3 的 controller：
      touch_idle1   m_BlendTreeConstantArray=1, NodeArray=1  → has_tree（正常）
      touch_idle12  m_BlendTreeConstantArray=0, NodeArray=0  → empty（游戏侧空壳）
    ```
    ⇒ BlendTree 数 >0 且首个 BlendTree 的 Node >0 判 has_tree，否则 empty。

    ## 为什么按 model 缓存
    一次体检里同一模型可能有多个缺失动作，读 bundle 很贵（几十 MB），缓存整个
    state→判定 映射，第二次以后零成本。
    """
    if model in _ANIM_CACHE:
        table = _ANIM_CACHE[model]
    else:
        table = {}
        try:
            import warnings
            warnings.filterwarnings('ignore')
            import UnityPy
            # ⚠️ 必须设，否则 UnityPy 对无版本标记的 bundle 直接放弃解析
            # （实测 feiteliedadi_3/shuixinghao_2 会报 "No valid Unity version found"）
            # 值与 extract_motions.py L42 保持一致
            UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
            import paths as P_
            bp = os.path.join(P_.LIVE2D_SRC, model)
            if os.path.isfile(bp):
                env = UnityPy.load(bp)
                acs = [o.read() for o in env.objects
                       if o.type.name == 'AnimatorController']
                if acs:
                    ac = acs[0]
                    nbh = {h: s for h, s in (ac.m_TOS or [])}
                    ctl = getattr(ac, 'm_Controller', None)
                    for smw in (getattr(ctl, 'm_StateMachineArray', None) or []):
                        data = getattr(smw, 'data', None)
                        if data is None:
                            continue
                        for stw in (getattr(data, 'm_StateConstantArray', None) or []):
                            d = getattr(stw, 'data', None)
                            if d is None:
                                continue
                            nid = getattr(d, 'm_NameID', None)
                            nm = nbh.get(nid)
                            if not nm:
                                continue
                            bt = getattr(d, 'm_BlendTreeConstantArray', None) or []
                            nnode = 0
                            if len(bt):
                                try:
                                    nnode = len(bt[0].data.m_NodeArray or [])
                                except Exception:
                                    nnode = 0
                            # 同名 state 只记一次；任一非空即判 has_tree
                            prev = table.get(nm)
                            cur = 'has_tree' if (len(bt) > 0 and nnode > 0) else 'empty'
                            if prev != 'has_tree':
                                table[nm] = cur
        except Exception:
            table = {}
        _ANIM_CACHE[model] = table

    out = {}
    for nm in state_names:
        out[nm] = table.get(nm, 'unknown')
    return out


def check_B_reachability(model, ctx):
    """B. 动作可达性"""
    out = []
    disk = ctx['disk_clips']
    if not disk:
        return [Issue(model, 'B', 'error', '磁盘无 motion3')]
    rows = ctx['map_rows']
    chain_v = ctx['chain']
    idle_groups = set(chain_v.get('idle_groups') or [])
    chain_keys = set((chain_v.get('chain') or {}).keys())
    action_targets = set()
    for r in rows:
        a = r.get('action')
        if isinstance(a, str) and a:
            action_targets.add(a)
        # at.action 也可能有
        at = r.get('at')
        if isinstance(at, dict):
            aa = at.get('action')
            if isinstance(aa, str) and aa:
                action_targets.add(aa)
    reachable = idle_groups | chain_keys | action_targets
    dead = disk - reachable
    if dead:
        out.append(Issue(model, 'B', 'warn',
                         '%d 个动作无法从任何入口触发: %s'
                         % (len(dead), sorted(dead)[:6])))
    # 反向：配置指向的动作磁盘上不存在
    #
    # ## 🔴 2026-12-05：拆成两类，且说清「能不能补」
    # 全库实测只有 3 例（配置引用的 2948 个动作里占 0.10%）：
    #   feiteliedadi_3/touch_idle12 · shuixinghao_2/touch_idle21 · tianlangxing_5/touch_drag10
    #
    # 这三例逐一查证过三条补齐路径，**全部走不通**：
    #   ① 从 bundle 重提 —— 已在 files/AssetBundles/live2d/<model> 里枚举全部
    #      AnimationClip（29/80/51 个），目标 clip 确实不存在。每模型只有一个 bundle
    #      （264 个 / 2.85 GB，无按动作拆分的子包），无其它来源。
    #   ② 跨模型借用 —— 各模型参数名互不相同（Param10 / ArtMesh271_Skinning / …），
    #      同名动作与本模型的参数覆盖只有 2%~37%，硬借等于让部位乱动。
    #   ③ 按配置合成 —— 配置只声明「播哪个动作」，不含轨迹数据，无从合成。
    #
    # ⇒ 正确行为就是「点了不播」，与游戏一致（游戏跑到这行也是空转）。
    #   但要让报告自己说明白，而不是留个 warn 让人反复琢磨。
    rng = ctx.get('ranges') or {}
    ghost_param = []      # 参数在 moc3 里：素材缺失
    ghost_redundant = []  # 参数不在 moc3 里：配置冗余，动作本就不属于该模型
    for _a in sorted(action_targets):
        if not _a or _a in disk:
            continue
        _pids = [str(_r['param']) for _r in rows
                 if _r.get('action') == _a and _r.get('param')]
        if _pids and rng:
            if any(p in rng for p in _pids):
                ghost_param.append((_a, _pids[0]))
            else:
                ghost_redundant.append((_a, _pids[0]))
        else:
            ghost_param.append((_a, None))

    if ghost_param:
        # 🔴 2026-12-05：**去真源核验**，不要只说「无法补齐」
        # 判据：读 bundle 的 AnimatorController，看该 state 的 BlendTree 是否为空。
        #   BlendTree 有 node  ⇒ 游戏侧有动作，是我们漏了（真缺陷）
        #   BlendTree 为空      ⇒ 游戏侧这个 state 本身就是空的，点了不播与游戏一致
        # 实测 feiteliedadi_3/touch_idle12：state 存在（index 44）但
        #   m_BlendTreeConstantArray=0、m_NodeArray=0，而正常动作 touch_idle1 是 1/1
        _probe = _probe_animator_states(model, [a for a, _ in ghost_param])
        _empty = [a for a, _ in ghost_param
                  if _probe.get(a) == 'empty']
        _has_tree = [a for a, _ in ghost_param
                     if _probe.get(a) == 'has_tree']
        _unknown = [a for a, _ in ghost_param
                    if _probe.get(a) == 'unknown']

        if _has_tree:
            out.append(Issue(model, 'B', 'error',
                             '%d 个动作【游戏侧 state 有 BlendTree 但 clip 缺失】'
                             '—— 这是我们提取漏了，需要补: %s'
                             % (len(_has_tree), _has_tree[:4])))
        if _empty:
            out.append(Issue(model, 'B', 'info',
                             '%d 个动作【游戏侧 state 的 BlendTree 为空】'
                             '—— 游戏运行时同样无动作可播，点了不播与游戏一致，非我方缺陷: %s'
                             % (len(_empty),
                                ['%s(参数 %s 存在)' % (a, p) if p else a
                                 for a, p in ghost_param if a in _empty][:4])))
        if _unknown:
            out.append(Issue(model, 'B', 'warn',
                             '%d 个动作素材缺失【判定失败】—— 无法读取 AnimatorController，'
                             '请人工核验: %s' % (len(_unknown), _unknown[:4])))

    if ghost_redundant:
        out.append(Issue(model, 'B', 'info',
                         '%d 个配置冗余【无需补齐】—— 参数不在本模型 moc3 里，'
                         '该动作本就不属于这个模型: %s'
                         % (len(ghost_redundant),
                            ['%s(参数 %s)' % (a, p) for a, p in ghost_redundant][:4])))
    return out


def check_C_param_ranges(model, ctx):
    """C. 参数量程完整性"""
    out = []
    rng = ctx['ranges']
    moc_ids = ctx['moc3_ids']
    if moc_ids and not rng:
        return [Issue(model, 'C', 'error',
                      'moc3 有 %d 参数但 moc3_param_ranges 缺本模型' % len(moc_ids))]
    if not rng:
        return []
    bad_order = []
    for pid, v in rng.items():
        lo, hi, dv = v.get('min'), v.get('max'), v.get('default')
        if lo is None or hi is None or dv is None:
            continue
        if not (float(lo) - 1e-6 <= float(dv) <= float(hi) + 1e-6):
            bad_order.append(pid)
    if bad_order:
        out.append(Issue(model, 'C', 'error',
                         '%d 个参数量程不自洽(min<=default<=max): %s'
                         % (len(bad_order), sorted(bad_order)[:5])))
    if moc_ids:
        missing = set(moc_ids) - set(rng.keys())
        if missing:
            out.append(Issue(model, 'C', 'warn',
                             '%d 个 moc3 参数无量程: %s'
                             % (len(missing), sorted(missing)[:5])))
    return out


def check_D_curve_order(model, ctx):
    """D. 曲线 Target 排序 —— **实测无害，只报 info**

    ## 🔴 2026-12-04 A/B 实验推翻了原假设
    原判据写的是「内核遇 Target 切换即停」，但那句话**没有任何源码或文档证据**，
    是我自己写的推测。做完对照实验后否证：

    `
    取 shuixinghao_2 的 idle15（1086 条曲线，312 处 PartOpacity→Model 乱序，
      乱序点之后还有 772 条 Parameter）
      A 乱序版（原文件）              变化 307 个参数
      B 排序版（按 Model→Param→Part 重排）变化 305 个参数
    ⇒ 两者几乎相同 ⇒ Cubism 内核按数组顺序**独立求值**，不检查 Target 顺序
    `

    全库 1808/8270（21.9%）未排序，若假设成立那 1780 个文件都会有大量参数失效，
    早就表现为「大面积动作不动」——但运行时实测 110/110 动作全部正常。

    ⇒ 降为 info：只记录分布，不当作缺陷。
    ## 保留这条检查的理由
    真源 motion3 是排序的（Cubism Editor 导出约定）。未排序说明我们的
    AnimationClip → motion3 转换没有遵循该约定，属于**保真度**问题不是功能问题。
    """
    unsorted = []
    total = 0
    for clip, path in ctx['motion_paths'].items():
        cs = motion_curves_segments_only(path)
        if cs is None:
            continue
        total += 1
        last = -1
        bad = False
        for c in cs:
            r = TARGET_ORDER.get(c.get('Target'))
            if r is None:
                r = 1
            if r < last:
                bad = True
                break
            last = r
        if bad:
            unsorted.append(clip)
    if unsorted:
        return [Issue(model, 'D', 'info',
                      '%d/%d 个 motion3 未按 Target 排序（实测无功能影响，仅保真度）'
                      % (len(unsorted), total))]
    return []


def check_E_drag_in_carry(model, ctx):
    """E. 实时拖拽参数不得进 carry"""
    out = []
    rows = ctx['map_rows']
    csc = ctx['clip_state_carry']
    if not csc:
        return []
    drag_params = set()
    for r in rows:
        if r.get('kind') == 'drag' and r.get('param'):
            drag_params.add(str(r['param']))
    if not drag_params:
        return []
    carry = set()
    for v in csc.values():
        carry |= set((v.get('carry') or {}).keys())
    hit = drag_params & carry
    if hit:
        out.append(Issue(model, 'E', 'error',
                         '实时拖拽参数被收进 carry（会压死拖动）: %s'
                         % sorted(hit)[:6]))
    return out


def check_F_split_calib(model, ctx):
    """F. 分屏线标定可达性

    ## 🔴 2026-12-04：原判据「曲线两端要变化」是错的
    原实现要求该参数在某 motion3 里有一条**值域会变**的曲线，否则报
    「标定两端相同 ⇒ la===lb ⇒ 拖动恒 null」。实测反例：

    `
    feiteliekaer_4 / touch_drag28  —— 已知**能拖**（用户实测通过）
      该参数在 106 个 motion3 里出现，值域全部是 [0, 0]（恒定）
    aersasi_3 / touch_drag5        —— 报 warn
      该参数在 3 个 motion3 里出现，值域也全部是 [0, 0]
    ⇒ 两者数据形态**完全相同**，一个能拖一个报错 ⇒ 判据没有区分力
    `

    ## 真正的标定机制
    前端 splitCalib **不读曲线**，它直接：
    `js
    core.setParameterValueById(pid, lo); core.update();
    const A = core.getDrawableVertexPositions(maskIdx);   // lo 端顶点
    core.setParameterValueById(pid, hi); core.update();
    const B = core.getDrawableVertexPositions(maskIdx);   // hi 端顶点
    `
    所以「能不能标定」取决于 **moc3 里该参数是否真的驱动某个 drawable**，
    与 motion3 曲线毫无关系。曲线恒定是正常的（分屏线不由动作驱动）。

    ## 本检查现在只做一件有意义的事
    确认该参数**在 moc3 里存在**（否则 setParameterValueById 静默失效）。
    顶点驱动性只能运行时验证，离线判不了，不在这里瞎报。
    """
    out = []
    rows = ctx['map_rows']
    rng = ctx.get('ranges') or {}
    for r in rows:
        if r.get('kind') != 'drag':
            continue
        pid = r.get('param')
        pd = r.get('parts_data')
        if not pid or not isinstance(pd, dict) or not pd.get('parts'):
            continue
        if rng and pid not in rng:
            out.append(Issue(model, 'F', 'error',
                             '分屏线参数 %s 不在 moc3 量程表里'
                             '（setParameterValueById 会静默失效）' % pid))
    return out


def check_H_fades(model, ctx):
    """H. 转场时长是否被 apply_motion_fades 回写

    ## 为什么这道检查必须有（2026-12-05 实测踩到）
    `extract_motions.py` 把 `Meta.FadeInTime/FadeOutTime` **写死 0.0**，
    真源转场时长由后处理 `apply_motion_fades.py` 回写。
    我只跑了提取、漏了后处理 ⇒ 1149 个文件全变 0.0 ⇒ 所有动作硬切。

    ## 判据
    把该模型所有 motion3 的 FadeInTime 与真源 `anim_state.json[model].fades` 对账：
      · 一致率 >= 90% ⇒ ok
      · 一致率 < 90%  ⇒ error「疑似漏跑 apply_motion_fades」
      · 真源无 fades 数据 ⇒ 跳过（无法判定）

    对账口径：fade = transitions.get(clip, default)，逐文件比。
    """
    out = []
    fades = (ctx.get('anim_fades') or {})
    if not fades:
        return out
    trans = fades.get('transitions') or {}
    dflt = fades.get('default')
    if dflt is None and not trans:
        return out
    paths = ctx.get('motion_paths') or {}
    if not paths:
        return out

    ok = 0
    bad = []
    for clip, path in paths.items():
        try:
            d = json.load(io.open(path, encoding='utf-8'))
        except Exception:
            continue
        mt = d.get('Meta') or {}
        got = mt.get('FadeInTime')
        if got is None:
            continue
        want = trans.get(clip, dflt)
        if want is None:
            continue
        if abs(float(got) - float(want)) < 1e-6:
            ok += 1
        else:
            bad.append('%s(实%s/应%s)' % (clip, got, want))

    total = ok + len(bad)
    if total == 0:
        return out
    ratio = ok / total
    if ratio < 0.9:
        out.append(Issue(model, 'H', 'error',
                         '转场时长与真源不符 %d/%d（一致率 %.0f%%）'
                         '—— 疑似漏跑 apply_motion_fades.py，动作会全部硬切。样例: %s'
                         % (len(bad), total, ratio * 100, bad[:3])))
    return out


def check_G_gated_sanity(model, ctx):
    """G. 门控数据自洽"""
    out = []
    gated = ctx['gated']
    if not gated:
        return []
    moc_ids = set(ctx['moc3_ids'] or [])
    bad_missing = [p for p in gated if moc_ids and p not in moc_ids]
    if bad_missing:
        out.append(Issue(model, 'G', 'error',
                         '%d 个门控参数不在 moc3（永远取不到值）: %s'
                         % (len(bad_missing), sorted(bad_missing)[:5])))
    bad_never = [p for p in gated if p in GATE_NEVER]
    if bad_never:
        out.append(Issue(model, 'G', 'error',
                         '%d 个门控参数是每帧动画量（会锁死待机，§637）: %s'
                         % (len(bad_never), sorted(bad_never)[:5])))
    return out


CHECKS = [
    ('A', '配置行对齐', check_A_config_align),
    ('B', '动作可达性', check_B_reachability),
    ('C', '参数量程', check_C_param_ranges),
    ('D', '曲线排序', check_D_curve_order),
    ('E', '拖拽参数污染', check_E_drag_in_carry),
    ('F', '分屏线标定', check_F_split_calib),
    ('G', '门控自洽', check_G_gated_sanity),
    ('H', '转场时长', check_H_fades),
]


# ════════════════════ 主流程 ════════════════════

def build_ctx(model, src_l2d, mc_model, ranges, smap_rows, index_live2d):
    mdir = os.path.join(P.LIVE2D_OUT, model, 'motion')
    motion_paths = {}
    if os.path.isdir(mdir):
        for fn in os.listdir(mdir):
            if fn.endswith('.motion3.json'):
                motion_paths[fn[:-len('.motion3.json')]] = os.path.join(mdir, fn)
    moc_ids = []
    mocp = os.path.join(P.GALLERY_OUT, 'moc3_params.json')
    d = load_json(mocp, {})
    if isinstance(d, dict):
        moc_ids = d.get(model) or []
    return {
        'src_l2d': src_l2d,
        'skin_tpl': SKIN_TPL,
        'map_rows': smap_rows,
        'chain': mc_model,
        'clip_state_carry': mc_model.get('clip_state_carry') or {},
        'anim_fades': ((ANIM_STATE.get(model) or {}).get('fades') or {}),
        'gated': mc_model.get('gated_params') or {},
        'ranges': ranges.get(model) or {},
        'moc3_ids': moc_ids,
        'disk_clips': set(motion_paths.keys()),
        'motion_paths': motion_paths,
        'index_live2d': index_live2d,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', help='只检查一个模型')
    ap.add_argument('--json', help='结果写 JSON')
    ap.add_argument('--fail-on', choices=['error', 'warn'], default='error')
    ap.add_argument('--verbose', '-v', action='store_true')
    args = ap.parse_args()

    print('[*] 加载数据源...')
    src_l2d = load_json(os.path.join(P.ROOT, 'inputs', 'azdata', 'ship_l2d.json'), {})
    global SKIN_TPL, ANIM_STATE
    SKIN_TPL = load_json(os.path.join(P.ROOT, 'inputs', 'azdata',
                                      'ship_skin_template.json'), {})
    ANIM_STATE = load_json(os.path.join(P.GALLERY_OUT, 'anim_state.json'), {})
    mc = load_json(os.path.join(P.GALLERY_OUT, 'motion_chain.json'), {})
    ranges = load_json(os.path.join(P.GALLERY_OUT, 'moc3_param_ranges.json'), {})
    smap = load_json(os.path.join(P.GALLERY_OUT, 'ship_l2d_map.json'), {})
    idx = load_json(os.path.join(P.GALLERY_OUT, 'index.json'), {})

    mc_models = mc.get('models') or {}
    if args.model:
        models = [args.model]
    else:
        models = sorted(d for d in os.listdir(P.LIVE2D_OUT)
                        if os.path.isdir(os.path.join(P.LIVE2D_OUT, d)))

    print('[*] 模型数: %d' % len(models))
    print()

    all_issues = []
    per_model = defaultdict(list)

    for i, m in enumerate(models, 1):
        ctx = build_ctx(m, src_l2d, mc_models.get(m) or {}, ranges,
                        smap.get(m) or [], None)
        for code, name, fn in CHECKS:
            try:
                got = fn(m, ctx)
            except Exception as e:
                got = [Issue(m, code, 'error', '检查异常: %s' % str(e)[:100])]
            for it in got:
                all_issues.append(it)
                per_model[it.level].append(it)
        if i % 20 == 0 or i == len(models):
            print('  ... %d/%d' % (i, len(models)))

    # ── 汇总 ──
    print()
    print('=' * 78)
    print('体检结果')
    print('=' * 78)
    lv = Counter(it.level for it in all_issues)
    print('  error: %d   warn: %d   info: %d' % (lv['error'], lv['warn'], lv['info']))
    print()

    # 按检查项统计
    by_check = defaultdict(lambda: Counter())
    for it in all_issues:
        by_check[it.check][it.level] += 1
    print('  按检查项:')
    for code, name, _ in CHECKS:
        c = by_check.get(code)
        if not c:
            print('    %s %-14s ✅ 全绿' % (code, name))
        else:
            print('    %s %-14s error=%d warn=%d' % (code, name, c['error'], c['warn']))
    print()

    # 按模型聚合（只列有 error 的）
    bad_models = defaultdict(list)
    for it in all_issues:
        if it.level == 'error':
            bad_models[it.model].append(it)
    if bad_models:
        print('  有 error 的模型: %d' % len(bad_models))
        for m in sorted(bad_models)[:20]:
            its = bad_models[m]
            print('    %-24s %d 项' % (m, len(its)))
            for it in its[:3]:
                print('        [%s] %s' % (it.check, it.msg[:110]))
        if len(bad_models) > 20:
            print('    ...（共 %d 个）' % len(bad_models))
    else:
        print('  ✅ 无 error')
    print()

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        io.open(args.json, 'w', encoding='utf-8', newline='\n').write(
            json.dumps({'models': len(models),
                        'level_counts': dict(lv),
                        'issues': [it.as_dict() for it in all_issues]},
                       ensure_ascii=False, indent=1))
        print('  已写: %s' % args.json)

    # 退出码
    if args.fail_on == 'warn':
        fail = lv['error'] + lv['warn'] > 0
    else:
        fail = lv['error'] > 0
    print()
    print('[%s]' % ('FAIL' if fail else 'PASS'))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
