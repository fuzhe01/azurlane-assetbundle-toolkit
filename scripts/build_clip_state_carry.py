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


def classify_clip(motion_path, ranges):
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
            carry[pid] = [round(vals[0], 4), round(vals[-1], 4)]
    return state, carry


def build_model(model):
    mdir = os.path.join(P.LIVE2D_OUT, model, 'motion')
    if not os.path.isdir(mdir):
        return None
    ranges = load_ranges(model)
    clips = {}
    for f in sorted(glob.glob(os.path.join(mdir, '*.motion3.json'))):
        clip = os.path.basename(f)[:-len('.motion3.json')]
        st, ca = classify_clip(f, ranges)
        if st or ca:
            clips[clip] = {'state': st}
            if ca:
                clips[clip]['carry'] = ca
    return clips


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
        for m, clips in result.items():
            e = models_d.setdefault(m, {})
            e['clip_state_carry'] = clips
            n += 1
        io.open(mcp, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(d, ensure_ascii=False, separators=(',', ':')))
        print('\n已写回 %d 个模型的 clip_state_carry → %s' % (n, mcp))


if __name__ == '__main__':
    main()
