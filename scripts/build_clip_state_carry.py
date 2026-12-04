#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 SIREN 口径生成 motion3 的 state / carry 分类。

## 来源（SIREN scripts/extract/motion.js:336-438 clipBoundaryState）
判据分两步，**先看参数本身的量程特性，再看 clip 内的采样值**：

```
state（开关型）—— 同时满足：
  ① defaultSwitchLike(rng)：moc 默认值贴 0 / ±1（容差 0.02）
     排除"默认值落在量程中间"的连续旋钮（否则会造出自己要求自己的死锁门控）
  ② allSwitchLike(values)：该 clip 全部采样值都贴 0 / ±1（容差 0.02）
     或 boundarySwitchLike(values, rng)：首末贴 0/±1，全程不越量程，且量程宽 ≤ 1.25
     （后者覆盖"带弹性过冲的开关曲线"）
  ⇒ state[pid] = [首值, 末值]
  ⚠️ 首末均为 0 也必须记（[0,0]）——那是有向图的回零边，剔除会让节点学不到"已归零"

carry（连续型）—— state 不成立时：
  首值或末值残留非零（|v| > 1e-4）
  ⇒ carry[pid] = [首值, 末值]
  连续摆位参数（All_X / man_Y / Param69 这类）走这条：只保留、不门控
```

## 与旧实现（infer_state_params.py 的 nonzero_end）的区别
旧判据只看「末值非 0 + 多 clip 一致 + 离散两态」，实测在 feiteliekaer_4 上只产出 12 个；
SIREN 口径产出 state 290 / carry 218（合计 508）。差距来自：
  · 旧判据把「首末均 0 的回零边」丢掉了（SIREN 明确要求保留）
  · 旧判据没有 carry 通道（连续摆位参数无处安放）
  · 旧判据要求「多 clip 末值彼此一致」，SIREN 不做这个约束

## 用法
    py -3 scripts/build_clip_state_carry.py --name feiteliekaer_4          # 单模型
    py -3 scripts/build_clip_state_carry.py --all --write                   # 全库写回
    py -3 scripts/build_clip_state_carry.py --name X --compare-siren        # 与 SIREN 对拍
"""
import argparse
import glob
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P  # noqa: E402

TOL = 0.02          # 贴 0/±1 的容差（SIREN 同值）
EPS = 1e-4          # carry 的"非零"阈值（SIREN 同值）
SPAN_MAX = 1.25     # boundarySwitchLike 的量程宽上限

# ═══ 门控排除表（2026-12-04 实测踩坑后新增，SIREN 没有这个）═══
# ## 症状
# 照搬 SIREN 的 gatedPids 后，feiteliekaer_4 的 `idle` / `idle1` / `idle10` 等
# **109 个 clip 全部带门控前置**，且前置是 `ParamEyeLOpen` / `ParamEyeROpen`
# （眼睛开合，moc 默认 = 1）。
# ⇒ 用户眨一下眼（运行时 eyeBlink 把 ParamEyeLOpen 拉到 0），
#   所有待机动作都会被拦 ⇒ **角色彻底点不动**。
# ## 为什么 SIREN 会中这个坑
# 它的 gatedPids 判据只看「moc 默认 == 1 且 某 clip 里 end==1 && start!=1」，
# **不排除每帧动画参数**。眼睛/口型/头部角度这类参数：
#   · moc 默认恰好是 1（睁眼）
#   · 某些 clip 里从 0 收到 1（闭→睁）
#   ⇒ 被误判成"前置开关"。
# ## 正确做法
# 项目 `scripts/infer_state_params.py` 早有一张 NEVER 表专门排这类参数
# （判据④「不在 NEVER 表里（眨眼/眼动/口型/头部角度/呼吸）」）。
# 门控推导必须复用同一张表 —— 前置开关是「图层/道具状态」，不是每帧姿态量。
GATE_EXCLUDE = {
    'ParamEyeLOpen', 'ParamEyeROpen', 'ParamEyeBallX', 'ParamEyeBallY',
    'ParamAngleX', 'ParamAngleY', 'ParamAngleZ', 'ParamMouthOpenY',
    'ParamMouthForm', 'ParamBreath', 'ParamBodyAngleX', 'ParamBodyAngleY',
    'ParamBodyAngleZ', 'ParamHairFront', 'ParamHairBack', 'ParamHairSide',
    # 眼笑（同样每帧驱动、默认可能为 1）
    'ParamEyeLSmile', 'ParamEyeRSmile',
}


def switch_like(v):
    """值是否贴着 0 / +1 / -1（容差 TOL）"""
    return min(abs(v), abs(v - 1.0), abs(v + 1.0)) <= TOL


def default_switch_like(rng):
    """moc 默认值是否贴 0/±1。rng 缺失时返回 True（与 SIREN 一致）。"""
    if not rng:
        return True
    d = rng.get('default')
    if d is None:
        return True
    return switch_like(float(d))


def all_switch_like(values, rng=None):
    """所有采样值都贴 0/±1（容差 TOL）。

    ## 为什么不加量程宽度保护（2026-12-04 实测纠正）
    我一开始给这里加了 `span > 1.25 → False`，结果与 SIREN 差了 202 个参数。
    查证发现：`Param31`(span 60) / `Hair_physics2`(span 60) / `ParamArmLAngle`(span 60)
    这类**宽量程参数在 SIREN 里确实被归进 state 表**（它们的采样值恰好都贴 0/±1），
    但它们**起播值恒为 0**，所以跨 clip 聚合时进不了 `statePids`，对运行时无影响。

    ⇒ 量程保护是多余的：第一级分类只管"这条曲线像不像开关"，
      第二级 `statePids` 才负责"这个参数有没有非零起播"。
      加在第一级反而把 SIREN 的分类搞乱了。宁可完全对齐 SIREN。
    """
    if not values:
        return False
    return all(switch_like(v) for v in values)


def boundary_switch_like(values, rng):
    """带弹性过冲的开关：首末贴 0/±1、全程不越量程、量程宽 ≤ SPAN_MAX"""
    if not rng:
        return False
    mn, mx = rng.get('min'), rng.get('max')
    if mn is None or mx is None:
        return False
    if (float(mx) - float(mn)) > SPAN_MAX:
        return False
    if not values:
        return False
    if not switch_like(values[0]) or not switch_like(values[-1]):
        return False
    return all(float(mn) - 0.05 <= v <= float(mx) + 0.05 for v in values)


def curve_values(segs):
    """从 motion3 Segments 提取采样值序列。

    ⚠️ 段结构：[type, t?, v?] 形式随类型不同——
      Linear/Stepped/Inverse: [op, t, v]          3 个数
      Bezier:                 [op, c1x,c1y,c2x,c2y, t, v]  7 个数
    起点值在 Segments[1]（第一段的起点），其余采样值取各段的终点值。
    """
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
            t, v = segs[i + 5], segs[i + 6]
            if isinstance(v, (int, float)):
                out.append(float(v))
            i += 7
        elif op in (0, 2, 3):
            if i + 2 >= len(segs):
                break
            t, v = segs[i + 1], segs[i + 2]
            if isinstance(v, (int, float)):
                out.append(float(v))
            i += 3
        else:
            break
    return out


def load_ranges(model):
    """读 moc3 参数量程：{pid: {min,max,default}}"""
    p = os.path.join(P.GALLERY_OUT or '', 'moc3_param_ranges.json')
    if not os.path.exists(p):
        return {}
    try:
        d = json.load(io.open(p, encoding='utf-8'))
    except Exception:
        return {}
    return d.get(model) or {}


def classify_clip(motion_path, ranges, drag_set=None):
    """返回 (state, carry)，各为 {pid: [首值, 末值]}"""
    try:
        d = json.load(io.open(motion_path, encoding='utf-8'))
    except Exception:
        return {}, {}
    state, carry = {}, {}
    for c in (d.get('Curves') or []):
        # ═══ 2026-12-04：必须同时收 PartOpacity（Target == "PartOpacity"）═══
        # SIREN 的 clipBoundaryState 不区分 Target —— 它对**全部绑定**跑同一套
        # 开关/连续判定（bindings 里既有 Parameters/ 也有 Parts/）。
        # 实测 feiteliekaer_4：`home` 动作有 211 条 PartOpacity 曲线，采样值全贴 0/1
        # ⇒ SIREN 全部判进 state（statePids 290 = 我方 79 + 这 211 个 Part*）。
        # 我第一版加了 `!= 'Parameter' → continue`，正好少掉这 211 个，
        # 导致 statePids 只有 79/290（27%）。去掉这个过滤即完全对齐。
        # ⚠️ Part* 不在 moc3 的 parameter.ids 里（它们是 part.ids），
        #    所以 ranges.get(pid) 返回 None ⇒ default_switch_like(None) 返回 True，
        #    这与 SIREN 对 Parts 的行为一致（它的 ranges 也只覆盖 parameter 表）。
        tgt = c.get('Target')
        if tgt not in ('Parameter', 'PartOpacity'):
            continue
        pid = str(c.get('Id'))
        vals = curve_values(c.get('Segments') or [])
        if not vals:
            continue
        rng = ranges.get(pid)
        if default_switch_like(rng) and (all_switch_like(vals, rng) or boundary_switch_like(vals, rng)):
            state[pid] = [round(vals[0], 4), round(vals[-1], 4)]
        elif abs(vals[0]) > EPS or abs(vals[-1]) > EPS:
            # 🔴 2026-12-04：实时拖拽参数不进 carry（见 drag_params_of 的注释）
            # 用户手在拖的参数由前端 splitMove/dragMove 逐帧写入，
            # carry 会让它每帧从 pins 重申 ⇒ 旧值覆盖新值 ⇒ 拖不动（§641）。
            if drag_set and pid in drag_set:
                continue
            carry[pid] = [round(vals[0], 4), round(vals[-1], 4)]
    return state, carry


_MAP_CACHE = {}


def _load_map():
    """读 ship_l2d_map.json（带缓存，全库跑时只读一次）"""
    if _MAP_CACHE:
        return _MAP_CACHE
    p = os.path.join(P.GALLERY_OUT or '', 'ship_l2d_map.json')
    if not os.path.exists(p):
        return _MAP_CACHE
    try:
        _MAP_CACHE.update(json.load(io.open(p, encoding='utf-8')) or {})
    except Exception:
        pass
    return _MAP_CACHE


def drag_params_of(model):
    """本模型里 kind == 'drag' 的参数集合（实时拖拽参数）。

    ## 为什么必须从 carry 里剔除（2026-12-04，§641）
    kind=='drag' 的行，值由前端 splitMove / dragMove **逐帧写入**
    （用户手在拖）。而 carry 会把首/末非零的参数当成「跨动作保留状态」，
    每帧从 pins 重申 ⇒ 旧值覆盖新值 ⇒ 表现为「拖不动」。

    实测 feiteliekaer_4 的 	ouch_drag28（分屏线）：carry 里 31 个 clip 都有它，
    拖动时 splitMove 明明写了新值，下一帧就被压回 29.9588。

    全库实测 17 个模型的 30 个 drag 参数被误收：
      ankelelqi_3(6) / aerbien_3(2) / gaoxiong_7(2) / feiteliekaer_4(1) 等。

    ⚠️ 前端已用 _applyCarryDragExclusion 兜底（剔除 carry/state/pins），
       但那只是补丁；数据源头干净才是根治。
    """
    smap = _load_map()
    rows = smap.get(model) or []
    out = set()
    for r in rows:
        if r.get('kind') == 'drag' and r.get('param'):
            out.add(str(r['param']))
    return out


def build_model(model):
    mdir = os.path.join(P.LIVE2D_OUT, model, 'motion')
    if not os.path.isdir(mdir):
        return None
    ranges = load_ranges(model)
    drag_set = drag_params_of(model)
    clips = {}
    for f in sorted(glob.glob(os.path.join(mdir, '*.motion3.json'))):
        clip = os.path.basename(f)[:-len('.motion3.json')]
        st, ca = classify_clip(f, ranges, drag_set)
        if st or ca:
            clips[clip] = {'state': st}
            if ca:
                clips[clip]['carry'] = ca
    return clips


def compute_gated(clips, ranges):
    """推导 gatedPids —— 参数前置门控集（SIREN runtime.js:54-65 逐字复现）。

    ## 判据（三步，顺序不能变）
    ```js
    // ① 起播值 !== 1 且 结束值 === 1 的参数 ⇒ 候选
    gated = { pid | 存在 clip: state[pid] = [start, end], end === 1 && start !== 1 }
    // ② moc 默认值 === 1 的 statePids 也加入（默认即满足，构成真前置）
    for (pid of statePids) if (paramDefault(pid) === 1) gated.add(pid)
    // ③ 最后**统一剔除** moc 默认 !== 1 的（默认给不出的"=1 起播"是动作自己驱动的姿态，不是前置）
    for (pid of gated) if (paramDefault(pid) !== 1) gated.delete(pid)
    ```

    ## 为什么第 ③ 步要统一剔除
    SIREN 注释原文：「前置还必须从 moc 默认即满足：游戏干净态的白名单为空、命中反应全放行，
    默认值给不出的"=1 起播"是动作曲线自己驱动的姿态值而非前置 —— 曲线起播即把它带到位，
    循环 idle 的回收段再把结束值吸收回去；按前置处理会让该分支永远不可达。」

    ## 为什么第 ① 步要排除 start === 1
    「排除自要求自供给的死锁：若一个分支以自身才是唯一 end=1 产出者的参数起播，
      算可产出会让该分支从 t0 起永久不可达。」

    ## 返回值
    { pid: default } —— 只含最终通过的，default 恒为 1（供前端断言）
    """
    # ① end===1 且 start!==1
    gated = set()
    for c in clips.values():
        for pid, v in (c.get('state') or {}).items():
            if not (isinstance(v, list) and len(v) >= 2):
                continue
            start, end = v[0], v[1]
            if end == 1 and start != 1:
                gated.add(pid)
    # statePids（起播 != 0）
    state_pids = set()
    for c in clips.values():
        for pid, v in (c.get('state') or {}).items():
            if isinstance(v, list) and v and v[0] != 0:
                state_pids.add(pid)
    # ② 默认值 == 1 的 statePids 也加入
    for pid in state_pids:
        r = ranges.get(pid)
        if r and r.get('default') == 1:
            gated.add(pid)
    # ③ 统一剔除默认值 != 1
    # ④ 剔除每帧动画参数（GATE_EXCLUDE）—— 关键，否则眨一次眼就锁死所有待机
    out = {}
    for pid in gated:
        if pid in GATE_EXCLUDE:
            continue
        r = ranges.get(pid)
        if r and r.get('default') == 1:
            out[pid] = 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', help='单模型')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--write', action='store_true', help='写回 motion_chain.json')
    ap.add_argument('--compare-siren', action='store_true', help='与 SIREN interaction.json 对拍')
    args = ap.parse_args()

    models = [args.name] if args.name else (
        [d for d in os.listdir(P.LIVE2D_OUT)
         if os.path.isdir(os.path.join(P.LIVE2D_OUT, d))] if args.all else [])
    if not models:
        ap.error('必须给 --name 或 --all')

    result = {}
    for m in models:
        r = build_model(m)
        if r is None:
            print('  [跳过] %s: 无 motion 目录' % m)
            continue
        result[m] = r
        n_state = len({p for c in r.values() for p in c.get('state', {})})
        n_carry = len({p for c in r.values() for p in c.get('carry', {})})
        print('  %-24s clips=%3d  state唯一=%3d  carry唯一=%3d'
              % (m, len(r), n_state, n_carry))

        if args.compare_siren:
            sp = os.path.join('.diag', 'ref_siren', 'SIREN-main', 'models',
                              m.rsplit('_', 1)[0], m, m + '.interaction.json')
            if os.path.exists(sp):
                sd = json.load(io.open(sp, encoding='utf-8'))
                s_state, s_carry = set(), set()
                for c in (sd.get('clips') or {}).values():
                    for pid, v in (c.get('state') or {}).items():
                        if isinstance(v, list) and v and v[0] != 0:
                            s_state.add(pid)
                    for pid in (c.get('carry') or {}):
                        s_carry.add(pid)
                o_state = {p for c in r.values() for p in c.get('state', {})}
                o_carry = {p for c in r.values() for p in c.get('carry', {})}
                print('      SIREN state=%d carry=%d' % (len(s_state), len(s_carry)))
                print('      state 交集 %d / 并集 %d (%.0f%%)'
                      % (len(o_state & s_state), len(o_state | s_state),
                         100.0 * len(o_state & s_state) / max(1, len(o_state | s_state))))
                print('      carry 交集 %d / 并集 %d (%.0f%%)'
                      % (len(o_carry & s_carry), len(o_carry | s_carry),
                         100.0 * len(o_carry & s_carry) / max(1, len(o_carry | s_carry))))
            else:
                print('      [无 SIREN 对拍数据]')

    if args.write and result:
        mcp = os.path.join(P.GALLERY_OUT, 'motion_chain.json')
        d = json.load(io.open(mcp, encoding='utf-8'))
        models_d = d.setdefault('models', {})
        n = 0
        n_gated = 0
        for m, clips in result.items():
            e = models_d.setdefault(m, {})
            e['clip_state_carry'] = clips
            # gatedPids 一并预计算（前端只读，不重复推导）
            g = compute_gated(clips, load_ranges(m))
            e['gated_params'] = g
            n_gated += len(g)
            n += 1
        io.open(mcp, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False, separators=(',', ':')))
        print('\n已写回 %d 个模型的 clip_state_carry + gated_params（门控参数合计 %d 个）→ %s'
              % (n, n_gated, mcp))


if __name__ == '__main__':
    main()
