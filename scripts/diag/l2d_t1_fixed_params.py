# -*- coding: utf-8 -*-
"""l2d_t1_fixed_params.py — T1 根因：touch_drag1/2/3 里哪些参数被「固定」了。

用户描述：
  「动作 touch_drag1/2/3 固定播放『丝袜大腿on 和 屁股丝袜off』的动画，
    当丝袜参数改变时，已经固定播放丝袜大腿on 和屁股丝袜off 的动画。」

⇒ 假设：这三个动作的曲线里，**丝袜/腿部相关参数被写成定值**，
   而且这些定值与玩家的丝袜设置无关 ⇒ 播出来的永远是同一套腿。

本脚本离线分析（不依赖浏览器）：
  ① 找出「丝袜/腿部」相关的全部参数（用官方中文名匹配）
  ② 对 touch_drag1/2/3 vs idle/idle9，逐个列出这些参数：
     有曲线？定值还是动画？值多少？
  ③ 关键：标出「在 touch_drag1/2/3 里被写死，而在其它动作里是变量」的参数
     —— 那就是「固定」的来源
"""
import json
import os
import re
import sys
import warnings

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")
BUNDLES = os.path.join(ROOT, "files", "AssetBundles", "live2d")

# 中文名关键词（丝袜/腿/脚）
KEYWORDS = ("丝袜", "袜", "腿", "脚", "鞋", "stock", "leg", "foot", "shoe", "sock",
            "裸足", "光腿")


def load_param_cn(ship):
    """从 Unity 源包读参数中文名。"""
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load

    p = os.path.join(BUNDLES, ship)
    if not os.path.isfile(p):
        return {}
    env = load(p)
    scripts, gos = {}, {}
    for o in env.objects:
        if o.type.name == "MonoScript":
            try:
                scripts[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
            except Exception:
                pass
        elif o.type.name == "GameObject":
            try:
                gos[o.path_id] = o.read().m_Name
            except Exception:
                pass
    out = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if scripts.get(d.m_Script.path_id if d.m_Script else 0, "") != "CubismDisplayInfoParameterName":
            continue
        go = gos.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")
        nm = (getattr(d, "Name", "") or "").strip()
        if go and nm:
            out[go] = nm
    return out


def curves_of(ship, group):
    f = os.path.join(LIVE2D, ship, "motion", group + ".motion3.json")
    if not os.path.isfile(f):
        return None
    with open(f, encoding="utf-8") as fh:
        d = json.load(fh)
    out = {}
    for c in d.get("Curves", []):
        pid = str(c.get("Id") or "").replace("Parameters/", "")
        segs = c.get("Segments") or []
        is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
        last = segs[-1] if segs else None
        # 是否为「动画」（值有变化）
        vals = [segs[i] for i in range(2, len(segs), 3)] if len(segs) > 2 else []
        varying = (len(vals) > 1 and (max(vals) - min(vals)) > 0.01)
        out[pid] = {"const": is_const, "last": last, "varying": varying,
                    "nv": len(vals), "segs": len(segs)}
    return out


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    cn = load_param_cn(ship)
    print(f"参数中文名 {len(cn)} 条\n")

    # ① 找出丝袜/腿部相关参数
    silk = {pid: nm for pid, nm in cn.items()
            if any(k in nm.lower() for k in KEYWORDS)}
    print("=" * 92)
    print(f"丝袜/腿/脚 相关参数：{len(silk)} 个")
    print("=" * 92)
    for pid, nm in sorted(silk.items()):
        print(f"  {pid:<14} {nm}")

    # ② 对比各动作
    groups = ["idle", "idle9", "idle2", "touch_drag1", "touch_drag2", "touch_drag3",
              "touch_idle14"]
    data = {}
    for g in groups:
        c = curves_of(ship, g)
        if c is None:
            print(f"\n  !! {g} 无 motion3")
            continue
        data[g] = c

    print("\n" + "=" * 92)
    print("矩阵：丝袜/腿参数在各动作里的状态")
    print("=" * 92)
    print("图例：`定值` = 曲线整段不变（**这就是「固定」**）；`动画` = 值有变化；`—` = 无该曲线")
    print()

    # 表头
    hdr = f"{'参数':<12}{'中文名':<20}" + "".join(f"{g.replace('touch_','T'):>13}" for g in groups)
    print(hdr)
    print("-" * 92)

    # 只列出「至少有一个动作有曲线」的
    rows = []
    for pid, nm in sorted(silk.items()):
        cells = []
        any_curve = False
        for g in groups:
            c = data.get(g) or {}
            if pid not in c:
                cells.append("—")
            else:
                any_curve = True
                info = c[pid]
                if info["varying"]:
                    cells.append(f"动画{info['last']:.2f}" if info["last"] is not None else "动画")
                elif info["const"]:
                    cells.append(f"定值{info['last']:.2f}" if info["last"] is not None else "定值")
                else:
                    cells.append(f"?{info['last']:.2f}" if info["last"] is not None else "?")
        if any_curve:
            rows.append((pid, nm, cells))

    for pid, nm, cells in rows:
        print(f"{pid:<12}{nm[:18]:<20}" + "".join(f"{c:>13}" for c in cells))

    # ③ 关键分析：「在 drag1/2/3 里定值 且 在别处是动画」= 最可能是「固定」来源
    print("\n" + "=" * 92)
    print("关键：在 touch_drag1/2/3 里被**写死**（定值）、而在其它动作里**有变化**的参数")
    print("=" * 92)
    suspects = []
    for pid, nm in silk.items():
        fixed_in_drag = 0
        varying_elsewhere = 0
        for g in ("touch_drag1", "touch_drag2", "touch_drag3"):
            c = data.get(g) or {}
            if pid in c and c[pid]["const"]:
                fixed_in_drag += 1
        for g in ("idle", "idle9", "idle2", "touch_idle14"):
            c = data.get(g) or {}
            if pid in c and c[pid]["varying"]:
                varying_elsewhere += 1
        if fixed_in_drag >= 2 and varying_elsewhere >= 1:
            suspects.append((pid, nm, fixed_in_drag, varying_elsewhere))

    if suspects:
        print(f"  候选 {len(suspects)} 个：")
        for pid, nm, fd, ve in suspects:
            # 打印它在各动作的值
            vals = []
            for g in groups:
                c = data.get(g) or {}
                if pid in c:
                    v = c[pid]["last"]
                    vals.append(f"{g}={v:.2f}" if v is not None else f"{g}=?")
                else:
                    vals.append(f"{g}=—")
            print(f"\n  ★ {pid}  {nm}")
            print(f"     drag 里定值 {fd}/3 次，别处有变化 {ve}/4")
            print(f"     {'  '.join(vals)}")
    else:
        print("  （没有符合该条件的参数）")

    # ④ 更宽：所有「在 drag1/2/3 里出现、且是定值」的参数
    print("\n" + "=" * 92)
    print("更宽：touch_drag1 里**全部定值**参数（这些是「被写死」的）")
    print("=" * 92)
    c1 = data.get("touch_drag1") or {}
    consts = [(pid, cn.get(pid, "?"), info) for pid, info in c1.items() if info["const"]]
    print(f"  定值 {len(consts)} 个 / 总曲线 {len(c1)} 条 = {len(consts)/max(1,len(c1))*100:.1f}%")
    for pid, nm, info in consts:
        print(f"    {pid:<12}{nm[:22]:<24} 值={info['last']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())