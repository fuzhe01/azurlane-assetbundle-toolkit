#!/usr/bin/env python3
"""导出皮肤级参数量程 `l2d_para_range` → Output/gallery_v2/l2d_para_range.json

真源（CS_BEHAVIOR_SPEC §四之二，已从 C# 侧反汇编确认）：
  皮肤配置 `l2d_para_range`（字典形态，`type(x)=="table"` 门控）
    → live2dpainting.lua:170-173  SetParaRange(name, range)
    → C# this->paraRanges[name] = [min,max]     (字段 0xE0)
    → FixedReactRange (RVA 0x3B83D97)           ← 唯一消费者
        react 激活（[this+0x48]!=0）⇒ 把参数值硬钳进 [min,max]

唯一有效来源 = `inputs/azdata/azdata_ship_skin_template.json` 的 94 个字典
（`ship_skin_template.json` 的 95 个非空字符串是另一种语义，`type=="table"` 会全部跳过）。

输出按 **prefab 名**（= Live2D 模型目录名，与 moc3_param_ranges.json 同键）。

用法：
  py -3 scripts/diag/export_l2d_para_range.py            # 生成 + 自检
  py -3 scripts/diag/export_l2d_para_range.py --check    # 只校验（CI/收尾用）
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "inputs", "azdata", "azdata_ship_skin_template.json")
OUT = os.path.join(ROOT, "Output", "gallery_v2", "l2d_para_range.json")
META = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")
MOC3 = os.path.join(ROOT, "Output", "gallery_v2", "moc3_param_ranges.json")

LOOK_PARAMS = ("ParamAngleX", "ParamAngleY", "ParamAngleZ", "ParamAngleYB", "ParamAngleZ2",
               "ParamBodyAngleX", "ParamBodyAngleY", "ParamEyeBallX", "ParamEyeBallY",
               "ParamNeckZ", "ParamNeckZ2", "ShentiX", "ShentiY", "ZhunxingX", "ZhunxingY")


def build():
    src = json.load(open(SRC, encoding="utf-8"))
    out = {}
    dup = {}
    for _k, v in src.items():
        if not isinstance(v, dict):
            continue
        pr = v.get("l2d_para_range")
        if not (isinstance(pr, dict) and pr):   # 真源 type=="table" 门控：空串/None/字符串全跳过
            continue
        pf = v.get("prefab")
        if not pf:
            continue
        norm = {}
        for name, rng in pr.items():
            if not (isinstance(rng, list) and len(rng) == 2):
                continue
            try:
                lo, hi = float(rng[0]), float(rng[1])
            except (TypeError, ValueError):
                continue
            if hi <= lo:                        # 量程反了/退化 ⇒ 跳过（C# 侧 range.Length==2 才不会崩，但无意义）
                continue
            norm[name] = [lo, hi]
        if not norm:
            continue
        if pf in out and out[pf] != norm:
            dup[pf] = dup.get(pf, 1) + 1
        out[pf] = norm
    return out, dup


def main():
    only_check = "--check" in sys.argv
    data, dup = build()
    n_params = sum(len(v) for v in data.values())
    print(f"① 有效量程：{len(data)} 个 prefab / {n_params} 条参数")
    if dup:
        print(f"   ⚠️ 同 prefab 多份量程（后者覆盖）：{dup}")

    # ② 与 moc3 参数表交叉：量程里的参数名必须在 moc3 里（否则钳制对不存在的参数无效）
    moc3 = json.load(open(MOC3, encoding="utf-8"))
    notin = {}
    for pf, pr in data.items():
        m = moc3.get(pf)
        for name in pr:
            if m is None:
                notin.setdefault("<prefab 不在 moc3 表>", []).append((pf, name))
            elif name not in m:
                notin.setdefault(name, []).append((pf, name))
    print(f"② 参数名不在该模型 moc3 表内的条目：{sum(len(v) for v in notin.values())}")
    for name, rows in sorted(notin.items()):
        pfs = sorted({r[0] for r in rows})
        print(f"   {name}: {len(rows)} 条，prefab {pfs[:6]}{' …' if len(pfs) > 6 else ''}")

    # ③ 影响面：look 通道六个参数里被量程钳住的条目
    meta = json.load(open(META, encoding="utf-8"))
    clipped = 0
    for pf, pr in data.items():
        for it in (meta.get(pf) or {}).get("look") or []:
            p, f = it.get("param"), it.get("factor")
            if p in pr and isinstance(f, (int, float)) and f > 0:
                lo, hi = pr[p]
                if f > hi or -f < lo:
                    clipped += 1
    print(f"③ 受此量程钳制的 look 条目：{clipped}")

    if only_check:
        if not os.path.exists(OUT):
            print("❌ --check：产物不存在")
            return 1
        old = json.load(open(OUT, encoding="utf-8"))
        same = (old == data)
        print(f"④ --check 产物一致：{same}（{OUT}）")
        return 0 if same else 1

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(f"④ 已写 {OUT}（{os.path.getsize(OUT)} B）")

    # ⑤ 回读自检（不落状态标签，读载荷）
    back = json.load(open(OUT, encoding="utf-8"))
    assert back == data, "回读不一致"
    print(f"⑤ 回读一致：{len(back)} prefab / {sum(len(v) for v in back.values())} 条")
    sample = "hailunna_4"
    print(f"   样本 {sample} = {json.dumps(back.get(sample), ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
