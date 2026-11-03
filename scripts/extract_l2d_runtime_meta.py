# -*- coding: utf-8 -*-
"""extract_l2d_runtime_meta.py — 提取 Unity 源包里「运行时表现层」的三类真源。

产出 `Output/gallery_v2/l2d_runtime_meta.json`：
  {
    "<模型>": {
      "char":  {"dragRateX":5.0,"dragRateY":3.0,"dampingTime":0.3,"responseClick":1},
      "look":  [{"param":"ParamAngleX","axis":"X","factor":30}, ...],
      "params": {"Param9":"下臂旋转", ...},      # 官方中文名
      "parts":  {"Part225":"口红 留下吻痕", ...}
    }
  }

真源（全部来自 MonoBehaviour，类名经 MonoScript.m_ClassName 确认，不按字段猜）：
  Live2dChar                    → DragRateX / DragRateY / DampingTime / ResponseClick
  CubismLookParameter           → Axis + Factor（头/身/眼三层跟随的增益）
  CubismDisplayInfoParameterName→ 参数官方中文名
  CubismDisplayInfoPartName     → 部件官方中文名

⚠️ 参数/部件的真名挂在 **GameObject** 上（组件自身 m_Name 为空），必须走 m_GameObject。
⚠️ 类名必须从 MonoScript.m_ClassName 取，不能按组件字段猜（同 §183 教训）。

用法:
  py -3 scripts/extract_l2d_runtime_meta.py            # 全量写盘
  py -3 scripts/extract_l2d_runtime_meta.py --check    # 只统计不写
  py -3 scripts/extract_l2d_runtime_meta.py --ship ougen_8
"""
import argparse
import json
import os
import sys
import warnings
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
warnings.filterwarnings("ignore")

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from paths import LIVE2D_SRC, GALLERY_OUT  # noqa: E402

ROOT = os.path.dirname(_HERE)
OUT_PATH = os.path.join(GALLERY_OUT, "l2d_runtime_meta.json")

AXIS_NAME = {0: "X", 1: "Y", 2: "Z"}
# 占位/无意义的显示名，保留但标记，前端可自行决定是否展示
PLACEHOLDER_NAMES = {"=====", "----", "====", "-", ""}


def load_gyro_map():
    """模型 → [{param, axis}]。来自 ship_l2d.json 的 gyro/gyro_x/gyro_y。

    gyro=1 表示该参数在手机端由陀螺仪驱动；gyro_x/gyro_y 指明是哪个轴。
    桌面端没有陀螺仪 ⇒ 前端用「鼠标位置映射」伪造（与 MuMu 模拟器同一思路）。
    全库只有 14 行 / 6 个模型，量极小，但缺了这些模型的视差/背景跟随就不动。
    """
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "inputs", "azdata")
    l2d_path = os.path.join(p, "ship_l2d.json")
    skin_path = os.path.join(p, "ship_skin_template.json")
    if not (os.path.isfile(l2d_path) and os.path.isfile(skin_path)):
        return {}
    try:
        with open(l2d_path, encoding="utf-8") as f:
            l2d = json.load(f)
        with open(skin_path, encoding="utf-8") as f:
            skin = json.load(f)
    except Exception:
        return {}

    def paint(sid):
        v = skin.get(str(sid)) or {}
        return v.get("painting") or ""

    out = {}
    for row in l2d.values():
        if not isinstance(row, dict):
            continue
        if str(row.get("gyro")) != "1":
            continue
        m = paint(row.get("ship_skin_id"))
        prm = row.get("parameter")
        if not m or not prm or prm == "empty":
            continue
        axis = "X" if str(row.get("gyro_x")) == "1" else ("Y" if str(row.get("gyro_y")) == "1" else "XY")
        rng = row.get("range")
        out.setdefault(m.lower(), []).append({"param": prm, "axis": axis, "range": rng})
    return out


def load_env(ship):
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    from UnityPy import load
    p = os.path.join(LIVE2D_SRC, ship)
    if not os.path.isfile(p):
        return None
    return load(p)


def extract_one(env):
    """从一个已加载的 bundle 提取四类数据。"""
    scripts = {}
    go_names = {}
    for o in env.objects:
        t = o.type.name
        if t == "MonoScript":
            try:
                scripts[o.path_id] = getattr(o.read(), "m_ClassName", "") or ""
            except Exception:
                pass
        elif t == "GameObject":
            try:
                go_names[o.path_id] = o.read().m_Name
            except Exception:
                pass

    out = {"char": None, "look": [], "params": {}, "parts": {}}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            d = o.read()
        except Exception:
            continue
        cls = scripts.get(d.m_Script.path_id if d.m_Script else 0, "")
        if not cls:
            continue
        go = go_names.get(getattr(getattr(d, "m_GameObject", None), "path_id", 0), "")

        if cls == "Live2dChar" and out["char"] is None:
            out["char"] = {
                "dragRateX": round(float(getattr(d, "DragRateX", 0) or 0), 4),
                "dragRateY": round(float(getattr(d, "DragRateY", 0) or 0), 4),
                "dampingTime": round(float(getattr(d, "DampingTime", 0) or 0), 4),
                "responseClick": int(getattr(d, "ResponseClick", 0) or 0),
            }
        elif cls == "CubismLookParameter":
            axis = getattr(d, "Axis", None)
            factor = getattr(d, "Factor", None)
            if go and axis is not None and factor is not None:
                out["look"].append({
                    "param": go,
                    "axis": AXIS_NAME.get(axis, str(axis)),
                    "factor": round(float(factor), 4),
                })
        elif cls == "CubismDisplayInfoParameterName":
            nm = (getattr(d, "Name", "") or "").strip()
            if go and nm:
                out["params"][go] = nm
        elif cls == "CubismDisplayInfoPartName":
            nm = (getattr(d, "Name", "") or "").strip()
            if go and nm:
                out["parts"][go] = nm
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只统计不写盘")
    ap.add_argument("--ship", default=None, help="只处理单个模型")
    args = ap.parse_args()
    if not os.path.isdir(LIVE2D_SRC):
        print(f"!! 源目录不存在: {LIVE2D_SRC}", file=sys.stderr)
        return 2

    ships = [args.ship] if args.ship else sorted(
        n for n in os.listdir(LIVE2D_SRC)
        if os.path.isfile(os.path.join(LIVE2D_SRC, n))
    )
    print(f"扫描 {len(ships)} 个源包 …")

    data = {}
    stat = Counter()
    fail = []
    for i, ship in enumerate(ships, 1):
        try:
            env = load_env(ship)
        except Exception as e:
            fail.append((ship, str(e)[:80]))
            continue
        if env is None:
            fail.append((ship, "源包不存在"))
            continue
        try:
            r = extract_one(env)
        except Exception as e:
            fail.append((ship, str(e)[:80]))
            continue
        if r["char"]:
            stat["char"] += 1
        if r["look"]:
            stat["look_models"] += 1
            stat["look_items"] += len(r["look"])
        if r["params"]:
            stat["param_models"] += 1
            stat["param_items"] += len(r["params"])
        if r["parts"]:
            stat["part_models"] += 1
            stat["part_items"] += len(r["parts"])
        # 只保留有内容的模型，控制体积
        if r["char"] or r["look"] or r["params"] or r["parts"]:
            data[ship] = r
        if i % 40 == 0:
            print(f"  … {i}/{len(ships)}")

    # 并入 gyro（来自 ship_l2d.json，不是 Unity 类；单独注入，避免改动上面的扫描逻辑）
    gyro = load_gyro_map()
    gcount = 0
    for m, items in gyro.items():
        rec = data.setdefault(m, {"char": None, "look": [], "params": {}, "parts": {}})
        rec["gyro"] = items
        gcount += len(items)
    if gyro:
        print(f"  并入 gyro: {len(gyro)} 个模型 / {gcount} 条")

    print("\n== 统计 ==")
    print(f"  有 Live2dChar      : {stat['char']} 个模型")
    print(f"  有 LookParameter   : {stat['look_models']} 个模型 / {stat['look_items']} 条")
    print(f"  有参数中文名       : {stat['param_models']} 个模型 / {stat['param_items']} 条")
    print(f"  有部件中文名       : {stat['part_models']} 个模型 / {stat['part_items']} 条")
    print(f"  产物模型数         : {len(data)}")
    if fail:
        print(f"  失败 {len(fail)} 个: {fail[:5]}")

    # 手感参数取值分布（判断是常量还是逐模型）
    if data:
        dist = Counter()
        for v in data.values():
            c = v.get("char")
            if c:
                dist[("dragRateX", c["dragRateX"])] += 1
                dist[("dragRateY", c["dragRateY"])] += 1
                dist[("dampingTime", c["dampingTime"])] += 1
                dist[("responseClick", c["responseClick"])] += 1
        print("\n== 手感参数取值分布（判断是否逐模型）==")
        grouped = {}
        for (k, val), n in dist.items():
            grouped.setdefault(k, {})[val] = n
        for k, vals in grouped.items():
            mark = "（常量，可写死）" if len(vals) == 1 else "（逐模型，必须读）"
            print(f"  {k:<14}{vals}  {mark}")

    if args.check:
        print("\n（--check 模式，未写盘）")
        return 0

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    size = os.path.getsize(OUT_PATH)
    print(f"\n✅ 写入 {OUT_PATH}  ({size/1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
