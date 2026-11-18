"""标尺：用 Unity+Cubism SDK 5-r.4 的输出，核对网页画廊的结果。

用途（对应 PROJECT_STATUS.md 里三个 blocked/待验证项）：
  · L6 遮罩/分屏（G-19）：游戏里 ArtMesh26 在 -30 档是否也裁在画布中心
  · feiteliekaer_4 灰块：856/857 双面雾层 + Param68/30 驱动 opacity 在游戏侧是否存在
  · L1 构图的中心坐标（264 个模型从未实测过中心）

不依赖 Playwright/CDP —— Unity 侧产出是 PNG + JSON，这里只做比对。

判据纪律（照抄项目 AGENTS.md DoD 6.5 + skills）：
  ① 判据必须读载荷（顶点/不透明度/像素），不读状态标签
  ② 必须能改一个自变量就翻转（模型/动作/时刻）
  ③ 阴性对照：拿一个已知不同的样本，必须报不一致
"""
import argparse
import json
from pathlib import Path


def load_snapshot(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def cmp_params(unity: dict, gallery: dict, tol=0.02, only=None):
    """逐参数比对。返回 (一致数, 总数, 最大偏差明细)。"""
    u = unity.get("params", {})
    g = gallery.get("params", {})
    common = set(u) & set(g)
    if only:
        common &= set(only)

    same = 0
    diffs = []
    for k in sorted(common):
        d = abs(float(u[k]) - float(g[k]))
        if d <= tol:
            same += 1
        else:
            diffs.append((k, float(u[k]), float(g[k]), d))
    diffs.sort(key=lambda x: -x[3])
    return same, len(common), diffs


def cmp_drawable_bbox(unity: dict, gallery: dict, tol_px=1.0):
    """比 drawable 顶点包围盒。这是判定区几何/构图的直接载荷。"""
    ub = {}
    for d in unity.get("drawables", []):
        v = d.get("v")
        if not v:
            continue
        xs = v[0::2]
        ys = v[1::2]
        ub[d["id"]] = (min(xs), min(ys), max(xs), max(ys))

    gb = {}
    for d in gallery.get("drawables", []):
        v = d.get("v")
        if not v:
            continue
        xs = v[0::2]
        ys = v[1::2]
        gb[d["id"]] = (min(xs), min(ys), max(xs), max(ys))

    common = set(ub) & set(gb)
    same = 0
    diffs = []
    for k in sorted(common):
        a, b = ub[k], gb[k]
        dmax = max(abs(a[i] - b[i]) for i in range(4))
        if dmax <= tol_px:
            same += 1
        else:
            diffs.append((k, a, b, dmax))
    diffs.sort(key=lambda x: -x[3])
    return same, len(common), diffs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unity", required=True, help="Unity 产出的 <组>_f<帧>.json")
    ap.add_argument("--gallery", required=True, help="画廊侧导出的同结构 JSON")
    ap.add_argument("--tol", type=float, default=0.02, help="参数容差")
    ap.add_argument("--tol-px", type=float, default=1.0, help="顶点容差（模型单位）")
    ap.add_argument("--top", type=int, default=10)
    a = ap.parse_args()

    u = load_snapshot(Path(a.unity))
    g = load_snapshot(Path(a.gallery))

    print(f"Unity   : {a.unity}")
    print(f"  模型 {u.get('model')}  组 {u.get('group')}  t={u.get('t')}")
    print(f"Gallery : {a.gallery}")
    print(f"  模型 {g.get('model')}  组 {g.get('group')}  t={g.get('t')}")
    print()

    # --- 参数 ---
    same, total, diffs = cmp_params(u, g, a.tol)
    rate = same / total * 100 if total else 0
    print(f"[参数] {same}/{total} 一致 ({rate:.1f}%)  容差 {a.tol}")
    if diffs:
        print(f"  偏差最大前 {min(a.top, len(diffs))} 条:")
        for k, uv, gv, d in diffs[:a.top]:
            print(f"    {k:28s} unity={uv:10.4f}  gallery={gv:10.4f}  Δ={d:.4f}")
    print()

    # --- 顶点 ---
    same2, total2, diffs2 = cmp_drawable_bbox(u, g, a.tol_px)
    rate2 = same2 / total2 * 100 if total2 else 0
    print(f"[顶点包围盒] {same2}/{total2} 一致 ({rate2:.1f}%)  容差 {a.tol_px}")
    if diffs2:
        print(f"  偏差最大前 {min(a.top, len(diffs2))} 条:")
        for k, uv, gv, d in diffs2[:a.top]:
            print(f"    {k:28s} unity={tuple(round(x,3) for x in uv)}")
            print(f"    {'':28s} galle={tuple(round(x,3) for x in gv)}  Δmax={d:.3f}")
    print()

    # --- 结论（明确"是否一致"，不给模糊话）---
    ok = (rate >= 99.0) and (rate2 >= 99.0)
    print("=" * 60)
    print("判定: " + ("一致 ✅" if ok else "不一致 ❌"))
    print("=" * 60)
    print()
    print("⚠️ 判据自检（必须能回答）：")
    print("   改哪个自变量会让结论翻转？ → 换一个模型/动作组/时刻，本脚本必须报不一致")
    print("   阴性对照怎么做？          → 拿两个不同皮肤的 snapshot 互比，必须 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
