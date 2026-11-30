#!/usr/bin/env python3
"""P2 前置：从我们的 motion3.json 烘焙 interaction.json（SIREN 同构格式）。

为什么需要：SIREN 的交互状态机（InteractionRuntime）消费 interaction.json，
结构 = {clips: {clip名: {duration, state:{pid:[start,end]}, carry:{pid:[start,end]}}}, animator}。
我们没有这个文件，但**数据完全可 derive** —— 实测 ougen_8/feiteliekaer_4 的
motion3 曲线首末值与 SIREN 产物逐项一致（如 ParamBox 1→0、All_X -0.458→-0.354）。

state vs carry 的区分（照 SIREN runtime.js 注释）：
  · state = 开关类状态，起播值非 0 的那些（跨动作继承、复位时要跳过）
  · carry = 连续摆位（场景位移等），只做保留不做门控
本脚本简化：两者都记录 [start,end]，由消费侧再按 SIREN 的判据过滤
（`start !== 0` 归 state）。这样数据层保持中立，判据集中在一处。

用法：
  py -3 scripts/diag/build_interaction_json.py --name ougen_8
  py -3 scripts/diag/build_interaction_json.py --all
"""
import argparse
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')
OUT = os.path.join(ROOT, 'Output', 'gallery_v2', 'interaction')


def curve_ends(seg):
    """取曲线的首值与末值。motion3 Segments 格式：[x0,y0, (op, ...)*]。

    段类型：0 线性(3个数: op,x,y) / 1 贝塞尔(7个数) / 2 阶跃 / 3 反阶跃。
    末值 = 最后一段的终值。
    """
    if not seg or len(seg) < 2:
        return None, None
    start = seg[1]
    i = 2
    last = start
    while i < len(seg):
        t = seg[i]
        if t == 1:
            if i + 6 >= len(seg):
                break
            last = seg[i + 6]
            i += 7
        elif t in (0, 2, 3):
            if i + 2 >= len(seg):
                break
            last = seg[i + 2]
            i += 3
        else:
            break
    return start, last


def build_model(model):
    mdir = os.path.join(L2D, model, 'motion')
    if not os.path.isdir(mdir):
        return None
    clips = {}
    for f in sorted(glob.glob(os.path.join(mdir, '*.motion3.json'))):
        clip = os.path.basename(f)[:-len('.motion3.json')]
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        meta = d.get('Meta') or {}
        state, carry = {}, {}
        for c in d.get('Curves') or []:
            if c.get('Target') != 'Parameter':
                continue
            pid = c.get('Id')
            if not pid:
                continue
            s, e = curve_ends(c.get('Segments') or [])
            if s is None:
                continue
            # ⚠️ **不要滤掉恒值曲线**：实测 SIREN 保留全部（touch_idle8 有 270 项，
            # 其中 ParamEyeLOpen:[1,1] 这类恒值也留着）。恒值对「状态前置判断」有意义
            # （起播=1 说明该状态本来就在），滤掉会让门控判据失真。
            # carry 判据照 SIREN runtime.js 的连续摆位/场景位移类
            low = str(pid).lower()
            if low.startswith('all_') or any(k in low for k in ('_x2', '_y2', 'size', 'angle')):
                carry[pid] = [s, e]
            else:
                state[pid] = [s, e]
        clips[clip] = {
            'duration': round(float(meta.get('Duration') or 0), 3),
            'events': [],          # 事件表：我们的导出暂无 AnimationEvent 数据，留空保持结构同构
            'state': state,
            'carry': carry,
        }
    if not clips:
        return None
    return {'clips': clips}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name')
    ap.add_argument('--all', action='store_true')
    args = ap.parse_args()

    models = ([args.name] if args.name
              else [d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d))])
    if not args.name and not args.all:
        ap.error('必须给 --name 或 --all')

    os.makedirs(OUT, exist_ok=True)
    n = 0
    for m in models:
        r = build_model(m)
        if not r:
            continue
        p = os.path.join(OUT, m + '.interaction.json')
        json.dump(r, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        n += 1
        if args.name:
            tot_s = sum(len(c['state']) for c in r['clips'].values())
            tot_c = sum(len(c['carry']) for c in r['clips'].values())
            print('%s: clips=%d state项=%d carry项=%d' % (m, len(r['clips']), tot_s, tot_c))
    print('产出 %d 个 interaction.json → %s' % (n, OUT))


if __name__ == '__main__':
    main()
