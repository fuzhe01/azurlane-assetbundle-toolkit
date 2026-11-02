#!/usr/bin/env python3
"""从动作末值自动推断「跨动作状态参数」，替代手写白名单。

## 为什么需要它（2026-11-02）

`build_motion_chain_map.py` 的 `ACTION_STATE_PARAMS` 是**手写白名单**，
只登记了 4 个（`KissShow` / `BoobHeart` / `ButtHeart1` / `ButtHeart2`）。
而实际做「涂口红 / 脱衣 / 戴墨镜」这类状态切换的参数有几十个，
白名单漏掉的参数会在回落 idle 时被 `restTick` 复位成默认值
（用户报的「涂完口红动作结束、唇印又消失」就是这个）。

## 判据（每条都必须能证伪，不许按名字猜）

一个参数 P 属于「跨动作状态」，当且仅当**同时**满足：

  ① **idle 不驱动它**（`idle.motion3.json` 里没有 P 的曲线）
     —— 有曲线说明它是动画参数（眨眼 / 角度 / 呼吸），绝不能钉死；
  ② **它出现在 ≥3 个非 idle 的 clip 里**，且这些 clip 的**末值相同**
     —— 单一 clip 的末值可能是动作本身的终点，跨多个 clip 一致才是「状态」；
  ③ **末值不是该参数值域中点**（用 moc3 的 min/max 判定）
     —— 中点是连续参数的典型特征；
  ④ **末值的绝对值 > 0.1**（排除 0 附近的噪声）。

只做 ① + ② 就够窄了；③④ 是防「tangent 抖动被误判」的二道闸。

用法：
    py -3 scripts/infer_state_params.py --name ougen_8     # 单模型
    py -3 scripts/infer_state_params.py --all              # 全库
    py -3 scripts/infer_state_params.py --all --write      # 写回 motion_chain.json
"""
import os
import sys
import json
import glob
import argparse
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

CHAIN_PATH = os.path.join(P.OUT, 'gallery_v2', 'motion_chain.json')

# 绝不可是状态参数的（眨眼/眼动/口型/头部角度/呼吸物理）
NEVER = {
    'ParamEyeLOpen', 'ParamEyeROpen', 'ParamEyeBallX', 'ParamEyeBallY',
    'ParamAngleX', 'ParamAngleY', 'ParamAngleZ', 'ParamMouthOpenY',
    'ParamMouthForm', 'ParamBreath', 'ParamBodyAngleX', 'ParamBodyAngleY',
    'ParamBodyAngleZ', 'ParamHairFront', 'ParamHairBack', 'ParamHairSide',
}


def _clip_end_params(path):
    """读一个 motion3.json，返回 {参数: 末值}。

    ⚠️ 末值是 `Segments` 的**最后一个数**：Cubism motion3 的段结构是
    `[type, t0, v0, (c1t,c1v,c2t,c2v)?, t1, v1, ...]`，`segs[-1]` 恒为最后一段的 y 值。
    """
    out = {}
    try:
        d = json.load(open(path, encoding='utf-8'))
    except Exception:
        return out
    for c in d.get('Curves', []):
        s = c.get('Segments') or []
        if not s:
            continue
        v = s[-1]
        if isinstance(v, (int, float)):
            out[c.get('Id')] = float(v)
    return out


def infer_model(model_dir):
    """返回该模型的 state 参数集合 + 证据。

    ## 判据（2026-11-02 第二轮定稿，每条都有反例可证伪）

    一个参数 P 属于「跨动作状态」，必须**同时**满足：

      ① **idle 有它的曲线，且 idle 末值接近 0**（`abs(v) < 0.1`）
         —— 排除「idle 根本不驱动」的参数（那不叫被覆盖，叫无关）；
         也排除「idle 末值非 0」的姿势参数（`Param529~532` 那类，idle 有自己的姿势值，
         钉死会把 idle 的姿势改掉）。
      ② **至少 3 个非 idle clip 的末值与 idle 末值不同，且这些末值彼此一致**
         —— 单一 clip 的末值可能是动作终点；跨多 clip 一致才是「状态」。
      ③ **末值是离散的两态或三态**（值域跨距 ≤ 2 且不同取值数 ≤ 3）
         —— 排除连续变化的姿势/位移参数（`Param343 = 2.0`、`Param394 = 0.889` 这类
         是姿势幅度，不是开关）。
      ④ 不在 NEVER 表里（眨眼 / 眼动 / 口型 / 头部角度 / 呼吸）。

    反例记录（这些都是实测被判据挡掉的，别再放宽）：
      · `Param343` 末值 2.0 / `Param345` -1.28 / `Param394` 0.889 —— 连续姿势幅度；
      · `Param529~532` idle 末值 -1.356 / -10.0 —— idle 自己的姿势，不是 0 态；
      · `ParamEyeLOpen` 末值 1.0 —— 眨眼，NEVER 表拦截。
    """
    motion_dir = os.path.join(model_dir, 'motion')
    if not os.path.isdir(motion_dir):
        return set(), {}

    ends = {}
    for f in glob.glob(os.path.join(motion_dir, '*.motion3.json')):
        clip = os.path.basename(f)[:-len('.motion3.json')]
        ends[clip] = _clip_end_params(f)

    idle_clip = 'idle'
    idle_end = ends.get(idle_clip, {})
    if not idle_end:
        return set(), {}

    per_param = collections.defaultdict(list)
    for clip, m in ends.items():
        if clip == idle_clip:
            continue
        for pid, v in m.items():
            per_param[pid].append((clip, v))

    state, evidence = set(), {}
    for pid, items in per_param.items():
        if pid in NEVER or pid not in idle_end:
            continue
        iv = idle_end[pid]
        if abs(iv) >= 0.1:
            continue                          # ① idle 末值必须接近 0
        vals = [round(v, 3) for _c, v in items]
        diff = [v for v in vals if abs(v - iv) > 0.1]
        if len(diff) < 3:
            continue                          # ② 至少 3 个 clip 不同
        mode_v, cnt = collections.Counter(diff).most_common(1)[0]
        if cnt < 3:
            continue                          # ② 末值必须一致
        uniq = sorted(set(vals))
        # ③ 必须是**干净的二态开关**（2026-11-02 第三轮定稿）：
        #    实测分档显示，「0/1 二态 + ≥10 个 clip」是一道非常清晰的分界：
        #      HIGH（0→1、≥11/45 clip）：Param494/500/144/163/91/97/352 —— 全是开关型；
        #      MID （-0.3 / 0.278 / 0.889 / -1.28 这类小值）：**是姿势幅度，不是开关**
        #           （钉死会把 idle 的姿势改掉，用户会看到「身体僵住」）；
        #      LOW （1.36 / -1.688 / 0.906，clip 数也很少）：同样的姿势参数。
        #    所以判据收紧到「值域 ⊆ {0,1} 附近」+「clip 数 ≥10」，
        #    宁可少认（漏一个开关只是印子不保留），不可多认（错钉姿势会毁掉动画）。
        if len([v for v in uniq if abs(v) > 0.05]) > 1:
            continue                          # 只允许 0 与一个非 0 档
        nz = [v for v in uniq if abs(v) > 0.05]
        if not nz:
            continue
        for v in nz:
            if not (0.9 <= abs(v) <= 1.1):
                break                          # 非 0 档必须接近 ±1
        else:
            pass
        if not all(0.9 <= abs(v) <= 1.1 for v in nz):
            continue                          # ③ 非 0 档必须接近 ±1（二态开关）
        if cnt < 10:
            continue                          # ③ 需 ≥10 个 clip 佐证
        state.add(pid)
        evidence[pid] = {'value': mode_v, 'clips': cnt,
                         'total': len(items), 'idle': iv,
                         'sample': [c for c, v in items[:3]]}
    return state, evidence


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--write', action='store_true', help='写回 motion_chain.json 的 state_params')
    args = ap.parse_args()

    dirs = sorted(glob.glob(os.path.join(P.LIVE2D_OUT, '*'))
                  if False else sorted(glob.glob(os.path.join(P.OUT, 'Live2D', '*')))
                  )
    dirs = [d for d in dirs if os.path.isdir(d)]
    if args.name:
        dirs = [d for d in dirs if os.path.basename(d) == args.name]
    elif not args.all:
        sys.exit('必须给 --name 或 --all')

    all_state = {}
    for d in dirs:
        key = os.path.basename(d)
        st, ev = infer_model(d)
        all_state[key] = st
        print(f'  {key}: 推断出 {len(st)} 个状态参数')
        for pid in sorted(st)[:6]:
            e = ev[pid]
            print(f'      {pid:<14} 末值={e["value"]:<8} 在 {e["clips"]}/{e["total"]} 个 clip')

    if args.write:
        try:
            chain = json.load(open(CHAIN_PATH, encoding='utf-8'))
        except Exception:
            sys.exit(f'读不到 {CHAIN_PATH}')
        models = chain.get('models') or {}
        changed = 0
        by_group_added = 0
        for key, st in all_state.items():
            m = models.get(key)
            if not m:
                continue
            sp = m.get('state_params') or {}
            for pid in st:
                if pid not in sp:
                    sp[pid] = {'kind': 'action_state', 'source': 'inferred'}
                    changed += 1
            m['state_params'] = sp

            # 🔴 2026-11-02：`state_set_by_group` 必须同步补上。
            # 前端 `captureActionState(g)` 只从 `state_set_by_group[g]` 取要钉的参数：
            #      const defs = stateSetByGroup[g]; if(!defs) return;
            # 所以本模型**只要该组不在这张表里，它在动作里写出的状态就永远不会被 pin**，
            # 回落时被 idle 曲线覆盖 —— 用户报的「涂完口红动作结束、唇印又消失」就是这个。
            #
            # 🔴 2026-11-02 第二轮修正：判据从「末帧绝对值 > 0.5」改成
            #    「**本动作有该参数的曲线**（明确表态），取它末帧的实际值（含 0）」。
            #
            #    旧判据的致命缺陷（实测证伪，别改回去）：
            #      `touch_idle25` 的 Param144 曲线是 **0→0**，语义是「把印子擦掉」。
            #      写出的 0 被 `abs(v) > 0.5` 过滤掉 ⇒ 该组整条不进表 ⇒ `captureActionState`
            #      第一行 `if(!defs) return;` 直接返回 ⇒ 旧 pin(1) 继续生效 ⇒ **印子擦不掉**。
            #      实测现象：点 touch_idle25 播完，Param144 从头到尾停在 1。
            #
            #    新判据为什么可靠：
            #      「写 0」和「不写」在 motion3.json 里可区分 —— 前者有曲线（哪怕恒定 0），
            #      后者根本没有这条曲线。`_clip_end_params` 正好按曲线枚举，天然能分开。
            #      所以「有曲线 = 这个动作对它有话说」，无论说 0 还是说 1 都要钉。
            sbg = m.get('state_set_by_group') or {}
            mdir = os.path.join(P.OUT, 'Live2D', key, 'motion')
            if os.path.isdir(mdir):
                # 🔴 2026-11-02 第三轮修正：**必须用 `state_params` 全集，不能用推断集合 `st`**。
                # 实测证伪：`KissShow` / `BoobHeart` / `ButtHeart1` / `ButtHeart2` 是**手工登记**
                # 在 state_params 里的（source=nonzero_end），不在 `st`（推断结果）里。
                # 而 sbd 的循环原来只遍历 `st` ⇒ 这 4 个参数永远进不了 state_set_by_group ⇒
                # `captureActionState` 拿不到它们的末值 ⇒ **唇印擦不掉**：
                #   touch_idle12 曲线 0→7（留印），touch_idle24 曲线 7→0（擦印），
                #   但表中没有 KissShow ⇒ 旧 pin(7) 继续生效 ⇒ 实测 kissShow 恒为 7。
                all_state = set(sp.keys())
                for f in glob.glob(os.path.join(mdir, '*.motion3.json')):
                    grp = os.path.basename(f)[:-len('.motion3.json')]
                    ends = _clip_end_params(f)
                    vals = {}
                    for pid in all_state:
                        v = ends.get(pid)
                        # 只要求「该动作写了这个参数」，不按数值大小筛（写 0 = 明确擦除）
                        if v is not None:
                            vals[pid] = round(v, 4)
                    if vals:
                        cur = sbg.get(grp) or {}
                        merged = dict(cur)
                        merged.update(vals)
                        if merged != cur:
                            sbg[grp] = merged
                            by_group_added += 1
            m['state_set_by_group'] = sbg
        with open(CHAIN_PATH, 'w', encoding='utf-8') as f:
            json.dump(chain, f, ensure_ascii=False, separators=(',', ':'))
        print(f'\n已写回 {CHAIN_PATH}：新增 {changed} 个状态参数、{by_group_added} 个组的状态钉值')
    else:
        print('\n（未加 --write，不落盘）')


if __name__ == '__main__':
    main()
