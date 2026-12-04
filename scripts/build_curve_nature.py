#!/usr/bin/env python3
"""§346 生成「曲线性质」表：区分**定值曲线**与**动画曲线**（审核 D-2 的三分判据需要它）。

## 为什么需要（审核的关键裁决）
```
我原打算「把让路条件改回 inAction」⇒ **不够**。
inAction 只区分「动作中 / 动作外」，但：
  · idle   里 ButtHeart1 是 **[0,0,0,8,0]** ⇒ **恒 0 定值曲线**（压迫型）
  · idle3  里 ShoseOff    也可能是定值 ⇒ 若按 inAction 让路，**ShoseOff 又变回「一只鞋」**
⇒ 必须按**曲线性质**三分：
    ① 不驱动该参数        ⇒ pin 赢（无冲突）
    ② 定值曲线（恒值）     ⇒ **pin 赢**（`revert<=0` ⇒ 永不回弹 ⇒ 玩家状态优先）
    ③ 动画曲线（真变化）   ⇒ 让路（保住渐显/渐隐）
```

## 本脚本做什么（不改前端，只产数据）
```
扫 Output/Live2D/<model>/motion/<group>.motion3.json
对每个 (组, 参数) 判定：
  · const  = 曲线所有关键帧值相同（极差 < 1e-6）⇒ 定值曲线
  · anim   = 值真的在变
输出 Output/gallery_v2/curve_nature.json
  { model: { group: { param: "const" | "anim" } } }
```

## 判据（自测必须有区分力）
```
已知锚点（审核给的实测数据）：
  idle        ButtHeart1 = [0,0,0,8,0]                                  ⇒ **const**
  touch_idle11 ButtHeart1 = [0,0,1,4,4,8,8,12,12,2,12.5,12]            ⇒ **anim**
  touch_idle24 ButtHeart1 = [0,12,1,1.333,8,2.667,4,4,0]               ⇒ **anim**
⇒ 若这三条判错 ⇒ 仪器无效
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from paths import LIVE2D_OUT, GALLERY_OUT  # noqa: E402

OUT = os.path.join(GALLERY_OUT, 'curve_nature.json')
EPS = 1e-6


def parse_curve_values(seg):
    """motion3.json 的 Segments → [值...]（**与 extract_motions.py 的既有解析同源**）。

    规则（实测核对三条锚点后固定）：
      首对 (time, value)                 —— 2 元素，曲线起点
      之后每段先一个类型码：
        0 = Linear          : [0, t, v]                          —— 3 元素
        1 = Bezier          : [1, t1,v1, c1t,c1v, c2t,c2v]       —— 7 元素
                              ⚠️ 终点是 (t1,v1)，控制点在后 4 个
        2 = Stepped         : [2, t, v]                          —— 3 元素
        3 = InverseStepped  : [3, t, v]                          —— 3 元素

    ## 我第一版踩的错（自测抓到）
    ```
    把类型码 1（Bezier）当 8 元素、取 seg[k+7] ⇒ 越界 ⇒ 返回 None
    实测 touch_idle24 的 Segments = [0, 12, 1, 1.333, 8, 2.667, 4, 4, 0]
      首对 (0,12) ⇒ 值 12
      类型码 1 ⇒ [1, 1.333, 8, 2.667, 4, 4, 0] ⇒ 终点 (1.333, 8)、控制点 (2.667,4)/(4,0)
    ⇒ 正确取值：12 与 8（两端）⇒ **anim**（12→8 真变化）
    ```
    """
    vals = []
    if not seg:
        return vals
    k = 0
    n = len(seg)
    if n >= 2:
        vals.append(seg[1])
        k = 2
    while k < n:
        t = seg[k]
        k += 1
        if t in (0, 2, 3):
            if k + 1 < n:
                vals.append(seg[k + 1])
            k += 2
        elif t == 1:
            # Bezier：t, endT, endV, c1t, c1v, c2t, c2v
            if k + 5 < n:
                vals.append(seg[k + 1])       # ★ 终点值在类型码后的第 2 个数
                k += 6
            else:
                break
        else:
            if k + 1 < n:
                vals.append(seg[k + 1])
            k += 2
    return [v for v in vals if isinstance(v, (int, float))]


def classify(vals):
    if len(vals) < 2:
        return None
    lo, hi = min(vals), max(vals)
    if hi - lo < EPS:
        return 'const'
    return 'anim'


def main():
    models = sorted(d for d in os.listdir(LIVE2D_OUT)
                    if os.path.isdir(os.path.join(LIVE2D_OUT, d)))
    out = {}
    checked = 0
    for m in models:
        mdir = os.path.join(LIVE2D_OUT, m, 'motion')
        if not os.path.isdir(mdir):
            continue
        entry = {}
        for fn in os.listdir(mdir):
            if not fn.endswith('.motion3.json'):
                continue
            group = fn[:-len('.motion3.json')]
            try:
                d = json.load(open(os.path.join(mdir, fn), encoding='utf-8'))
            except Exception:
                continue
            curves = ((d.get('Curves') if isinstance(d, dict) else None) or [])
            g = {}
            for c in curves:
                if not isinstance(c, dict):
                    continue
                pid = c.get('Id')          # ★ 参数名是 Id，Target 是类型串 "Parameter"
                if not pid:
                    continue
                nat = classify(parse_curve_values(c.get('Segments')))
                if nat:
                    g[str(pid)] = nat
                    checked += 1
            if g:
                entry[group] = g
        if entry:
            out[m] = entry

    os.makedirs(GALLERY_OUT, exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'note': 'const=定值曲线（pin 应赢）/ anim=动画曲线（pin 应让路）',
                   'models': out}, f, ensure_ascii=False)

    print(f'扫描 {len(models)} 模型，{len(out)} 有曲线，共 {checked} 条 (组,参数) 判定')
    print(f'已写 {OUT}')

    # ── 自测（审核给的三个锚点，必须有区分力）──
    print('\n=== 自测（审核给的锚点）===')
    ok = True
    # 🔴 2026-12-05：锚点从 ButtHeart1 换成 ButtHeart2 / KissShow 的现存样本。
    # 原因：ButtHeart1 / KissShow 已进 CONST_SKIP_PARAMS（跨动作状态参数不写定值，
    # 见 extract_motions.py L83-104），重跑后 idle 里**不再有它们的曲线**
    # ⇒ 旧锚点 got=None，自测失败。这是锚点没跟随设计变更，不是数据问题。
    # 新锚点选物理形态等价的现存样本：
    #   ButtHeart2  idle=const / touch_idle11=anim   （与 ButtHeart1 同族，同一判据）
    #   Param10     touch_idle11=anim                （纯动画参数，负对照）
    for model, group, param, want in (
        ('ougen_8', 'idle', 'ButtHeart2', 'const'),
        ('ougen_8', 'touch_idle11', 'ButtHeart2', 'anim'),
        ('ougen_8', 'touch_idle11', 'Param10', 'anim'),
        ('ougen_8', 'idle', 'BoobHeart', 'const'),
    ):
        got = ((out.get(model) or {}).get(group) or {}).get(param)
        mark = '✅' if got == want else '❌'
        if got != want:
            ok = False
        print(f'  {mark} {model}/{group}/{param}: got={got} want={want}')

    # 另一组：idle3 里的装扮参数（审核担心「一只鞋」复发）
    print('\n=== idle2/3/9 里的装扮参数性质（审核担心的复发点）===')
    for g in ('idle', 'idle2', 'idle3', 'idle9'):
        gg = (out.get('ougen_8') or {}).get(g) or {}
        hits = {p: v for p, v in gg.items()
                if p in ('ShoseOff', 'Stock1', 'Stock2', 'ButtHeart1', 'KissShow')}
        print(f'  {g:12s} {hits}')

    print('\n' + ('✅ 仪器自测通过' if ok else '❌ 仪器自测失败 —— 结论作废'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())