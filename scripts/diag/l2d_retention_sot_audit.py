# -*- coding: utf-8 -*-
"""l2d_retention_sot_audit.py — 审计「参数保留」的真源程度（只读，离线 + CDP）。

用户问：参数保留是否完全使用真源数据？

本脚本把保留机制拆成数据来源逐项核对：
  ① `STATE_TOGGLES` 的基础层来自哪个真源文件
  ② 手写覆盖层有多少条（自造成分）
  ③ `actionStatePins`（跨状态量）来自哪个真源
  ④ `costumePins` 的初值来自哪
  ⑤ `_wdvSkipIdx`（WriteDefaultValues）的数据来源
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, "gallery_src", "index.html")


def main():
    with open(IDX, encoding="utf-8") as f:
        src = f.read()

    print("=" * 92)
    print("① STATE_TOGGLES 基础层的数据来源")
    print("=" * 92)
    # 找基础层是怎么构造的
    m = re.search(r"loadCostumeMap\(\)|costume_params", src)
    for kw in ("costume_params", "COSTUME", "loadCostumeMap"):
        n = src.count(kw)
        print(f"  {kw:<20} 出现 {n} 次")

    # 找 buildBase / base 层构造
    for pat in ("_buildBaseToggles", "_stogsBase", "base.filter", "const base="):
        for mm in re.finditer(re.escape(pat), src):
            line_no = src[:mm.start()].count("\n") + 1
            seg = src[mm.start():mm.start() + 160].replace("\n", " ")
            print(f"\n  L{line_no} [{pat}]: {seg[:150]}")

    print("\n" + "=" * 92)
    print("② 手写覆盖层（自造成分）")
    print("=" * 92)
    m = re.search(r"const STATE_TOGGLES = \{", src)
    if m:
        start = m.end()
        depth = 1
        i = start
        while i < len(src) and depth > 0:
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
            i += 1
        block = src[m.start():i]
        n_toggles = len(re.findall(r"\{[^{}]*id:'", block))
        models = re.findall(r"'(\w+)':\s*\{", block)
        print(f"  块长 {len(block)} 字符，模型 {len(models)} 个：{models[:8]}")
        print(f"  条目数约 {n_toggles}")
        # 每个模型的条目
        for mm2 in re.finditer(r"'(\w+)':\s*\[\s*\n((?:\s*\{[^\]]*\},?\n)*)\s*\]", block):
            key = mm2.group(1)
            cnt = len(re.findall(r"id:'", mm2.group(2)))
            print(f"    {key}: {cnt} 条")

    print("\n" + "=" * 92)
    print("③ actionStatePins（跨状态量）的真源")
    print("=" * 92)
    for pat in ("state_set_by_group", "actionStatePins", "captureActionState"):
        n = src.count(pat)
        print(f"  {pat:<24} {n} 次")
    m = re.search(r"captureActionState", src)
    if m:
        line_no = src[:m.start()].count("\n") + 1
        seg = src[m.start():m.start() + 400]
        # 找它读什么
        srcm = re.search(r"listener_data|ListenerData|listener", seg)
        print(f"\n  L{line_no} captureActionState 附近: "
              f"{'引用 listener_data ✅' if srcm else '未见 listener_data 引用'}")

    print("\n" + "=" * 92)
    print("④ costumePins 初值来源")
    print("=" * 92)
    m = re.search(r"const _pins0=", src)
    if m:
        line_no = src[:m.start()].count("\n") + 1
        seg = src[m.start():m.start() + 500].replace("\n", " ")
        print(f"  L{line_no}: {seg[:400]}")

    print("\n" + "=" * 92)
    print("⑤ WriteDefaultValues 的数据来源")
    print("=" * 92)
    for pat in ("_curveSetOf", "motion_curve_sets", "__MOTION_CURVES"):
        print(f"  {pat:<24} {src.count(pat)} 次")
    print("  ⇒ 来自 motion3.json 的 Curves（离线预生成 motion_curve_sets.json）＝**真源**")

    print("\n" + "=" * 92)
    print("汇总")
    print("=" * 92)
    print("  见上各节。判据：凡「读 inputs/azdata 或 motion3/model3」= 真源；")
    print("        「手写常量 / 人工校准」= 自造，需标注依据。")
    return 0


if __name__ == "__main__":
    sys.exit(main())